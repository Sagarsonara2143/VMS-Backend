"""Gate security contracts exercised against PostgreSQL with forced RLS."""

from unittest.mock import patch

from django.db import DatabaseError
from rest_framework.test import APIClient

from src.billing_app.models import PlanValidation
from src.organization_app.models import Branch
from src.organization_app.services.masters import branch_access, save_master
from src.role_app.enums import Permission
from src.role_app.exception import RoleAccessDenied
from src.role_app.models import Assignment
from src.tenant_app.exception import IsolationUnavailableError
from src.tenant_app.tests.companies import CompanyTestCase, scope
from src.user_app.models import User

from ..exception import GateReferenceUnavailable
from ..models import Gate, GateRegistration, GuardAssignment
from ..services.security import change_guard, resolve_registration, rotate_registration


class GateSecurityTests(CompanyTestCase):
    def setUp(self):
        super().setUp()
        self.branch = save_master(self.first.actor, Branch, {
            "name": "Main", "code": "MAIN", "kind": "office", "address": "Test address",
        }, None)
        self.gate = save_master(self.first.actor, Gate, {
            "name": "Reception", "code": "G1", "branch_id": self.branch.pk,
            "kind": "main", "direction": "both",
        }, None)
        self.guard = self.member(self.first, "guard", Permission.GATE)
        self.email = User.objects.get(pk=self.guard.user_id).email

    def grant_branch(self):
        branch_access(self.first.actor, self.branch.pk, email=self.email, grant=True)

    def assign(self):
        self.grant_branch()
        change_guard(self.first.actor, self.gate.pk, email=self.email, grant=True)

    def test_guard_needs_current_assignment_and_branch_access(self):
        path = "security/gates/"
        self.assertEqual(self.api("get", self.guard, path).json()["data"]["count"], 0)
        with self.assertRaises(RoleAccessDenied):
            change_guard(self.first.actor, self.gate.pk, email=self.email, grant=True)
        self.assign()
        result = self.api("get", self.guard, path)
        self.assertStatus(result, 200)
        self.assertEqual(result.json()["data"]["count"], 1)
        change_guard(self.first.actor, self.gate.pk, email=self.email, grant=True)
        branch_access(self.first.actor, self.branch.pk, email=self.email, grant=False)
        self.assertEqual(self.api("get", self.guard, path).json()["data"]["count"], 0)

    def test_guard_assignment_denies_foreign_tenant_and_unprivileged_actor(self):
        self.grant_branch()
        path = f"gates/{self.gate.pk}/guards/"
        body = {"email": self.email, "grant": True}
        self.assertStatus(self.api("post", self.second.actor, path, body), 404)
        self.assertStatus(self.api("post", self.guard, path, body), 403)
        self.assertStatus(self.api("post", self.first.actor, path, body), 200)
        self.assertStatus(self.api("get", self.guard, path), 403)
        change_guard(self.first.actor, self.gate.pk, email=self.email, grant=False)
        self.assertEqual(self.api("get", self.guard, "security/gates/").json()["data"]["count"], 0)

    def test_unscoped_and_foreign_database_queries_cannot_read_assignments(self):
        self.assign()
        self.assertFalse(GuardAssignment.objects.exists())
        with scope(actor_id=self.second.admin.pk, tenant_id=self.second.tenant_id):
            self.assertFalse(GuardAssignment.objects.exists())
            with self.assertRaises(DatabaseError):
                GuardAssignment.objects.create(tenant_id=self.second.tenant_id, gate=self.gate,
                                               branch=self.branch, user=self.second.admin)

    def test_rotation_disable_and_public_response(self):
        path = f"gates/{self.gate.pk}/registration/"
        first = self.api("post", self.first.actor, path, {})
        self.assertStatus(first, 200)
        token = first.json()["data"]["token"]
        client = APIClient()
        response = client.post("/api/v1/public/gates/resolve/", {"token": token}, format="json")
        self.assertStatus(response, 200)
        self.assertEqual(set(response.json()["data"]), {"company_name", "branch_name", "gate_name"})
        second = self.api("post", self.first.actor, path, {}).json()["data"]
        self.assertEqual(second["version"], 2)
        with self.assertRaises(GateReferenceUnavailable):
            resolve_registration(token)
        self.assertEqual(resolve_registration(second["token"])["gate_name"], "Reception")
        self.assertStatus(self.api("post", self.first.actor, path + "disable/", {}), 200)
        with self.assertRaises(GateReferenceUnavailable):
            resolve_registration(second["token"])
        self.assertFalse(GateRegistration.objects.exists())

    def test_reassigned_gate_invalidates_reference_and_guard_assignment(self):
        self.assign()
        token = rotate_registration(self.first.actor, self.gate.pk)["token"]
        branch = save_master(self.first.actor, Branch, {
            "name": "Other", "code": "OTHER", "kind": "office", "address": "Test address",
        }, None)
        save_master(self.first.actor, Gate, {"branch_id": branch.pk}, self.gate.pk)
        with self.assertRaises(GateReferenceUnavailable):
            resolve_registration(token)
        self.assertEqual(self.api("get", self.guard, "security/gates/").json()["data"]["count"], 0)

    def test_audit_failure_rolls_back_reference(self):
        with patch("src.gate_app.services.security._record", side_effect=RuntimeError("test")):
            with self.assertRaises(RuntimeError):
                rotate_registration(self.first.actor, self.gate.pk)
        with scope(actor_id=self.first.admin.pk, tenant_id=self.first.tenant_id):
            self.assertFalse(GateRegistration.objects.exists())

    def test_invalid_input_and_foreign_registration_return_safe_errors(self):
        self.assertStatus(self.api("post", self.second.actor,
                                   f"gates/{self.gate.pk}/registration/", {}), 404)
        client = APIClient()
        self.assertStatus(client.post("/api/v1/public/gates/resolve/", {"token": "invalid"}, format="json"), 404)
        self.assertStatus(client.post("/api/v1/public/gates/resolve/", {"tenant_id": str(self.first.tenant_id)},
                                      format="json"), 400)

    def test_revoking_permission_immediately_denies_guard(self):
        self.assign()
        with scope(actor_id=self.provider.pk, tenant_id=self.first.tenant_id, onboarding="provider"):
            Assignment.objects.filter(tenant_id=self.first.tenant_id, user_id=self.guard.user_id).delete()
        self.assertStatus(self.api("get", self.guard, "security/gates/"), 403)

    def test_unpaid_company_and_inactive_gate_cannot_resolve(self):
        from django.utils import timezone

        token = rotate_registration(self.first.actor, self.gate.pk)["token"]
        save_master(self.first.actor, Gate, {"is_active": False}, self.gate.pk)
        with self.assertRaises(GateReferenceUnavailable):
            resolve_registration(token)
        save_master(self.first.actor, Gate, {"is_active": True}, self.gate.pk)
        with scope(onboarding="provider"):
            PlanValidation.objects.filter(application_id=self.first.application_id).update(revoked_at=timezone.now())
        with self.assertRaises(GateReferenceUnavailable):
            resolve_registration(token)

    def test_missing_rls_fails_closed(self):
        with patch("src.gate_app.services.security._require_rls", side_effect=IsolationUnavailableError):
            self.assertStatus(self.api("post", self.first.actor,
                                       f"gates/{self.gate.pk}/registration/", {}), 503)

    def test_public_resolver_requires_csrf(self):
        token = rotate_registration(self.first.actor, self.gate.pk)["token"]
        client = APIClient(enforce_csrf_checks=True)
        self.assertStatus(client.post("/api/v1/public/gates/resolve/", {"token": token}, format="json"), 403)

    def test_guard_without_permission_and_audit_failure_leave_no_assignment(self):
        user = self.member(self.first, "no-gate-permission", Permission.BRANCH)
        email = User.objects.get(pk=user.user_id).email
        branch_access(self.first.actor, self.branch.pk, email=email, grant=True)
        with self.assertRaises(RoleAccessDenied):
            change_guard(self.first.actor, self.gate.pk, email=email, grant=True)
        self.grant_branch()
        with patch("src.gate_app.services.security._record", side_effect=RuntimeError("test")):
            with self.assertRaises(RuntimeError):
                change_guard(self.first.actor, self.gate.pk, email=self.email, grant=True)
        with scope(actor_id=self.first.admin.pk, tenant_id=self.first.tenant_id):
            self.assertFalse(GuardAssignment.objects.exists())

    def test_existing_administrator_upgrade_is_explicit_scoped_and_idempotent(self):
        from src.gate_app.services.provisioning import enable_gate_administration
        from src.role_app.constants import SYSTEM_ROLE_GRANTS
        from src.role_app.enums import SystemRole
        from src.role_app.services.access import effective_permissions

        with patch.dict(SYSTEM_ROLE_GRANTS, {SystemRole.ADMIN: SYSTEM_ROLE_GRANTS[SystemRole.ADMIN] - {Permission.GATE}}):
            legacy = self.company("legacy")
        self.assertNotIn(Permission.GATE, effective_permissions(legacy.actor))
        self.assertTrue(enable_gate_administration(legacy.actor))
        self.assertFalse(enable_gate_administration(legacy.actor))
        self.assertIn(Permission.GATE, effective_permissions(legacy.actor))
        member = self.member(self.first, "custom-administrator", Permission.ASSIGN, Permission.ORGANIZATION)
        with self.assertRaises(RoleAccessDenied):
            enable_gate_administration(member)

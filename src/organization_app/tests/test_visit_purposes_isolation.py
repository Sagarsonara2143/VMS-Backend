"""Real PostgreSQL tests: require the visit-purpose migration and restricted test role."""

from django.db import DatabaseError

from src.role_app.enums import Permission
from src.tenant_app.tests.companies import CompanyTestCase, scope
from src.user_app.models import User

from ..models import Branch, VisitPurpose
from ..services.masters import branch_access, save_master


class VisitPurposeIsolationTests(CompanyTestCase):
    def setUp(self):
        super().setUp()
        self.own = save_master(self.first.actor, VisitPurpose,
                               {"name": "Meeting", "code": "MEETING", "description": "Meet a host."}, None)
        self.foreign = save_master(self.second.actor, VisitPurpose, {"name": "Meeting", "code": "MEETING"}, None)

    def test_rls_hides_unscoped_and_foreign_purposes(self):
        self.assertFalse(VisitPurpose.objects.exists())
        with scope(actor_id=self.first.admin.pk, tenant_id=self.first.tenant_id):
            self.assertEqual(list(VisitPurpose.objects.values_list("id", flat=True)), [self.own.pk])
            self.assertEqual(VisitPurpose.objects.filter(pk=self.foreign.pk).update(name="Taken"), 0)
        with self.assertRaises(DatabaseError), scope(actor_id=self.first.admin.pk, tenant_id=self.first.tenant_id):
            VisitPurpose.objects.filter(pk=self.own.pk).update(tenant_id=self.second.tenant_id)

    def test_foreign_ids_are_unavailable_for_read_update_and_deactivation(self):
        path = f"visit-purposes/{self.foreign.pk}/"
        self.assertStatus(self.api("get", self.first.actor, path), 404)
        self.assertStatus(self.api("patch", self.first.actor, path, {"name": "Taken"}), 404)
        self.assertStatus(self.api("delete", self.first.actor, path), 404)

    def test_codes_remain_reserved_after_deactivation(self):
        self.assertStatus(self.api("delete", self.first.actor, f"visit-purposes/{self.own.pk}/"), 200)
        self.assertStatus(self.api("post", self.first.actor, "visit-purposes/",
                                   {"name": "Duplicate", "code": "meeting"}), 409)
        row = self.api("get", self.first.actor, f"visit-purposes/{self.own.pk}/").json()["data"]
        self.assertFalse(row["is_active"])

    def test_branch_operator_needs_assignment_and_only_reads_active_purposes(self):
        user = self.member(self.first, "purpose-reader", Permission.BRANCH)
        self.assertEqual(self.api("get", user, "visit-purposes/").json()["data"]["results"], [])
        branch = save_master(self.first.actor, Branch,
                             {"name": "Main", "code": "MAIN", "kind": "office", "address": "1 Test Street"}, None)
        branch_access(self.first.actor, branch.pk, email=User.objects.get(pk=user.user_id).email, grant=True)
        save_master(self.first.actor, VisitPurpose, {"name": "Inactive", "code": "OLD", "is_active": False}, None)
        result = self.api("get", user, "visit-purposes/").json()["data"]["results"]
        self.assertEqual([row["id"] for row in result], [str(self.own.pk)])
        self.assertStatus(self.api("post", user, "visit-purposes/", {"name": "Denied", "code": "DENIED"}), 403)

    def test_audit_failure_rolls_back_new_purpose(self):
        from unittest.mock import patch

        with patch("src.organization_app.services.masters._audit", side_effect=RuntimeError("synthetic failure")):
            with self.assertRaises(RuntimeError):
                save_master(self.first.actor, VisitPurpose, {"name": "Rolled back", "code": "ROLLBACK"}, None)
        with scope(actor_id=self.first.admin.pk, tenant_id=self.first.tenant_id):
            self.assertFalse(VisitPurpose.objects.filter(code="ROLLBACK").exists())

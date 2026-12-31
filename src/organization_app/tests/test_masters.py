"""DB-free API contract and permission checks for organization masters."""

from contextlib import nullcontext
from io import StringIO
from unittest.mock import patch
from uuid import uuid4

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import OperationalError
from django.test import SimpleTestCase
from rest_framework.test import APIClient

from src.role_app.enums import Permission
from src.role_app.exception import RoleAccessDenied, RoleTargetUnavailable
from src.role_app.services.access import Actor
from src.user_app.models import User
from ..models import Branch, Department, Employee
from ..services import masters

SERVICE = "src.organization_app.services.masters."


class MasterTests(SimpleTestCase):
    def setUp(self) -> None:
        self.user = User(email="person@example.org")
        self.actor = Actor(self.user.pk, uuid4(), "test")
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)
        self.base = f"/api/v1/tenants/{self.actor.tenant_id}/"
        self.fields = dict(name="Plant", code="PLANT", kind="plant", address="Street")

    def test_anonymous_denied(self) -> None:
        self.assertEqual(APIClient().get(self.base + "branches/").status_code, 401)

    def test_branch_creation_and_scoped_identity(self) -> None:
        with patch(SERVICE + "save_master", return_value=Branch(**self.fields)) as save:
            response = self.client.post(self.base + "branches/", self.fields, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(save.call_args.args[0].tenant_id, self.actor.tenant_id)
        self.assertNotIn("tenant_id", response.json()["data"])

    def test_list_applies_active_filter_only_when_supplied(self) -> None:
        for query, expected in (("", None), ("?active=", None), ("?active=true", True), ("?active=false", False)):
            with self.subTest(query), patch(SERVICE + "read", return_value=(0, [])) as read:
                self.assertEqual(self.client.get(self.base + "branches/" + query).status_code, 200)
                self.assertIs(read.call_args.args[2].get("active"), expected)

    def test_reject_privileged_fields_and_unknown_choice(self) -> None:
        for extra in ({"tenant_id": str(uuid4())}, {"id": str(uuid4())}, {"kind": "invalid"}):
            response = self.client.post(self.base + "branches/", self.fields | extra, format="json")
            self.assertEqual(response.status_code, 400)

    def test_paid_capacity_blocks_extra_branches(self) -> None:
        from ..exception import MasterConflict
        with (
            patch(SERVICE + "master_scope", return_value=nullcontext({Permission.ORGANIZATION})),
            patch(SERVICE + "capacity", return_value=1),
            patch.object(Branch.objects, "filter") as branches,
            patch.object(Branch, "save") as save,
        ):
            branches.return_value.count.return_value = 1
            with self.assertRaises(MasterConflict):
                masters.save_master(self.actor, Branch, self.fields, None)
            save.assert_not_called()
            branches.assert_called_once_with(tenant_id=self.actor.tenant_id, is_active=True)

    def test_branch_operator_cannot_create_branches(self) -> None:
        with patch(SERVICE + "master_scope", return_value=nullcontext({Permission.BRANCH})):
            response = self.client.post(self.base + "branches/", self.fields, format="json")
            self.assertEqual(response.status_code, 403)

    def test_cross_branch_reference_rejected(self) -> None:
        employee = Employee(branch_id=uuid4(), department_id=uuid4(), designation_id=uuid4())
        with patch(SERVICE + "scoped") as scoped:
            scoped.return_value.filter.return_value.filter.return_value.first.side_effect = [
                Branch(), None
            ]
            with self.assertRaises(RoleTargetUnavailable):
                masters._validate(employee, self.actor, {Permission.BRANCH})
            scoped.assert_called_with(Department, self.actor, {Permission.BRANCH})
            scoped.return_value.filter.assert_any_call(is_active=True, branch_id=employee.branch_id)

    def test_grant_requires_both_permissions(self) -> None:
        for grant in (Permission.ORGANIZATION, Permission.BRANCH, Permission.ASSIGN):
            with patch(SERVICE + "master_scope", return_value=nullcontext({grant})):
                with self.assertRaises(RoleAccessDenied):
                    masters.branch_access(self.actor, uuid4(), email=self.user.email, grant=True)

    def test_delete_deactivates(self) -> None:
        uid = uuid4()
        with patch(SERVICE + "save_master") as save:
            response = self.client.delete(self.base + f"employees/{uid}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(save.call_args.args[2:], ({"is_active": False}, uid))

    def test_gate_direction_required(self) -> None:
        response = self.client.post(
            self.base + "gates/",
            {"name": "North", "code": "N", "branch_id": str(uuid4()), "kind": "main"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_directory_diagnostic(self) -> None:
        with patch("src.tenant_app.management.commands.check_tenant_setup.connection") as db:
            cursor = db.cursor.return_value.__enter__.return_value
            cursor.fetchall.return_value = [("billing_app_trialsubscription",)]
            cursor.fetchone.side_effect = [(True,), None, None]
            with self.assertRaises(CommandError) as error:
                call_command("check_tenant_setup", stdout=StringIO())
            self.assertIn("bypasses RLS", str(error.exception))
            self.assertIn("tenant_app_tenant missing", str(error.exception))
            self.assertIn("SELECT on billing_app_trialsubscription", str(error.exception))
            cursor.fetchall.return_value = []
            cursor.fetchone.side_effect = [(False,), (True, True, True), (True, True, True)]
            output = StringIO()
            call_command("check_tenant_setup", stdout=output)
            self.assertIn("passed", output.getvalue())

    def test_directory_diagnostic_handles_database_failure_without_connection_details(self) -> None:
        with patch("src.tenant_app.management.commands.check_tenant_setup.connection") as db:
            db.cursor.side_effect = OperationalError("private connection details")
            output = StringIO()
            with self.assertRaises(CommandError) as error:
                call_command("check_tenant_setup", stdout=output)
            self.assertIn("Verify local PostgreSQL", str(error.exception))
            self.assertNotIn("private connection details", str(error.exception))
            self.assertNotIn("passed", output.getvalue())

    def test_dashboard_requires_authorized_scope(self) -> None:
        url = self.base + "dashboard/"
        self.assertEqual(APIClient().get(url).status_code, 401)
        with patch(SERVICE + "master_scope", side_effect=RoleAccessDenied):
            self.assertEqual(self.client.get(url).status_code, 403)

    def test_branch_dashboard_counts_only_scoped_rows_without_billing(self) -> None:
        with (
            patch(SERVICE + "master_scope", return_value=nullcontext({Permission.BRANCH})),
            patch(SERVICE + "scoped") as scoped,
            patch(SERVICE + "purchased_plan") as plan,
        ):
            scoped.return_value.filter.return_value.count.return_value = 2
            response = self.client.get(self.base + "dashboard/")
            data = response.json()["data"]
            self.assertEqual(data["tenant_id"], str(self.actor.tenant_id))
            self.assertIsNone(data["subscription"])
            self.assertFalse(data["is_company_admin"])
            self.assertEqual(data["counts"]["branches"], 2)
            self.assertEqual(scoped.call_count, 5)
            for call in scoped.call_args_list:
                self.assertEqual(call.args[1].tenant_id, self.actor.tenant_id)
                self.assertEqual(call.args[1].user_id, self.user.pk)
            plan.assert_not_called()
            self.assertIn("no-store", response["Cache-Control"])

    def test_organization_management_does_not_confer_billing(self) -> None:
        with (
            patch(SERVICE + "master_scope", return_value=nullcontext({Permission.ORGANIZATION})),
            patch(SERVICE + "scoped"),
            patch(SERVICE + "is_company_admin", return_value=False),
            patch(SERVICE + "purchased_plan") as plan,
        ):
            self.assertIsNone(masters.dashboard(self.actor)["subscription"])
            plan.assert_not_called()

    def test_dashboard_discloses_only_purchased_terms_to_admin(self) -> None:
        from django.utils import timezone

        terms = {
            "name": "Standard", "price": "30.00", "currency": "USD", "cycle": "monthly",
            "employee_limit": 10, "gate_limit": 3, "branch_limit": 2, "monthly_visit_limit": 500,
            "storage_gb": 10,
        }
        with (
            patch(SERVICE + "master_scope", return_value=nullcontext({Permission.ORGANIZATION})),
            patch(SERVICE + "scoped") as scoped,
            patch(SERVICE + "is_company_admin", return_value=True) as admin,
            patch(SERVICE + "purchased_plan") as plan,
        ):
            scoped.return_value.filter.return_value.count.return_value = 0
            plan.return_value = {
                "terms": dict(terms, created_by="private"), "status": "active",
                "valid_until": timezone.now(), "paid_through": None, "customer_id": "private",
            }
            response = self.client.get(self.base + "dashboard/")
            membership = response.json()["data"]
            self.assertTrue(membership["is_company_admin"])
            self.assertEqual(membership["subscription"]["terms"], terms)
            self.assertNotIn("customer_id", membership["subscription"])
            admin.assert_called_once_with(tenant_id=self.actor.tenant_id, actor_id=self.user.pk)
            plan.assert_called_once_with(self.actor.tenant_id)

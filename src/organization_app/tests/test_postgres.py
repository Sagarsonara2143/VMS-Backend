"""Synthetic PostgreSQL checks for tenant and branch service boundaries.

All fixtures and policy DDL target temporary tables. The normal Django runner
still requires a dedicated test database; the local verification script calls
these cases explicitly without Django's database creation or flush lifecycle.
"""

from importlib import import_module
from unittest.mock import patch
from uuid import uuid4

from django.db import IntegrityError, connection, transaction
from django.test import TransactionTestCase

from src.gate_app.models import Gate
from src.role_app.enums import Permission
from src.role_app.exception import RoleAccessDenied, RoleTargetUnavailable
from src.role_app.models import Assignment, Role, RoleEvent, RolePermission
from src.role_app.services.access import Actor
from src.tenant_app.exception import TenantAccessDeniedError
from src.tenant_app.models import Membership, Tenant
from src.tenant_app.services.context import tenant_context

from ..models import Branch, BranchAccess, Department, Designation, Employee, MasterEvent
from ..services import masters
from ..serializers.employee_import import EmployeeImportRow


class BranchPolicyTests(TransactionTestCase):
    tables = (Tenant, Membership, Role, RolePermission, Assignment, RoleEvent,
              Branch, BranchAccess, Department, Designation, Employee, MasterEvent, Gate)

    def setUp(self) -> None:
        quote = connection.ops.quote_name
        with connection.cursor() as cursor:
            cursor.execute("SELECT rolsuper OR rolbypassrls FROM pg_roles WHERE rolname = current_user")
            self.assertFalse(cursor.fetchone()[0], "Use a restricted local database role")
            self.addCleanup(self.drop_fixtures)
            for model in self.tables:
                table = model._meta.db_table
                if model in (RoleEvent, MasterEvent):
                    # Runtime audit access is INSERT-only. Build empty event
                    # fixtures from model fields without requesting SELECT.
                    columns = [
                        f"{quote(field.column)} {field.db_type(connection)}"
                        + ("" if field.null else " NOT NULL")
                        for field in model._meta.local_fields
                    ]
                    cursor.execute(f"CREATE TEMP TABLE {quote(table)} ({', '.join(columns)})")
                else:
                    cursor.execute(f"CREATE TEMP TABLE {quote(table)} (LIKE public.{quote(table)} INCLUDING ALL)")
                for field in model._meta.local_fields:
                    if field.get_internal_type() not in {"AutoField", "BigAutoField", "SmallAutoField"}:
                        continue
                    cursor.execute(
                        "SELECT c.relnamespace = pg_my_temp_schema() FROM pg_class c "
                        "WHERE c.oid = pg_get_serial_sequence(%s, %s)::regclass",
                        [f"pg_temp.{table}", field.column],
                    )
                    self.assertEqual(cursor.fetchone(), (True,), "Fixture sequence must be temporary")

        self.first = Tenant.objects.create(code="fixture-a", name="Fixture A", status="active")
        self.second = Tenant.objects.create(code="fixture-b", name="Fixture B", status="active")
        self.operator = Actor(uuid4(), self.first.pk, "foundation-check")
        self.admin = Actor(uuid4(), self.first.pk, "foundation-check")
        self.other = Actor(uuid4(), self.second.pk, "foundation-check")
        self.no_permission = Actor(uuid4(), self.first.pk, "foundation-check")
        for actor in (self.operator, self.admin, self.other, self.no_permission):
            Membership.objects.create(tenant_id=actor.tenant_id, user_id=actor.user_id)
        for actor, permission in ((self.operator, Permission.BRANCH), (self.admin, Permission.ORGANIZATION),
                                  (self.other, Permission.BRANCH)):
            role = Role.objects.create(tenant_id=actor.tenant_id, name=str(actor.user_id))
            RolePermission.objects.create(role=role, code=permission)
            Assignment.objects.create(tenant_id=actor.tenant_id, user_id=actor.user_id, role=role)

        self.assigned = Branch.objects.create(
            tenant=self.first, code="assigned", name="Assigned", kind="office", address="Fixture")
        self.unassigned = Branch.objects.create(
            tenant=self.first, code="unassigned", name="Unassigned", kind="office", address="Fixture")
        self.foreign = Branch.objects.create(tenant=self.second, code="foreign", name="Foreign", kind="office", address="Fixture")
        for actor, branch in ((self.operator, self.assigned), (self.other, self.foreign)):
            BranchAccess.objects.create(tenant_id=actor.tenant_id, user_id=actor.user_id, branch=branch)
        self.gates = [Gate.objects.create(tenant_id=branch.tenant_id, branch=branch, code=branch.code,
                                         name=branch.name, kind="main", direction="both")
                      for branch in (self.assigned, self.unassigned, self.foreign)]

        # Reuse frozen migration SQL, never migrate or alter persistent tables.
        statements = []
        for module in ("src.tenant_app.migrations.0002_directory_rls",
                       "src.role_app.migrations.0002_role_rls",
                       "src.organization_app.migrations.0002_master_rls"):
            for operation in import_module(module).Migration.operations:
                statements.extend(sql.strip() for sql in operation.sql.split(";") if sql.strip())
        with connection.cursor() as cursor:
            # Validate seeded relationships before FORCE RLS hides fixtures
            # from the non-bypass owner during constraint validation.
            for sql in sorted(statements, key=lambda sql: "ADD CONSTRAINT" not in sql):
                cursor.execute(sql)

    @classmethod
    def drop_fixtures(cls) -> None:
        quote = connection.ops.quote_name
        with connection.cursor() as cursor:
            for model in reversed(cls.tables):
                cursor.execute(f"DROP TABLE IF EXISTS pg_temp.{quote(model._meta.db_table)} CASCADE")

    def read(self, actor: Actor, model=Branch, pk=None):
        return masters.read(actor, model, {"page": 1, "search": ""}, pk)

    def test_operator_lists_only_assigned_branch_and_gates(self) -> None:
        count, rows = self.read(self.operator)
        self.assertEqual(count, 1)
        self.assertEqual([row.pk for row in rows], [self.assigned.pk])
        self.assertEqual([row.pk for row in self.read(self.operator, Gate)[1]], [self.gates[0].pk])
        self.assertFalse(Branch.objects.exists(), "Transaction scope must be cleared")

    def test_admin_and_second_company_have_independent_scope(self) -> None:
        self.assertEqual({row.pk for row in self.read(self.admin)[1]}, {self.assigned.pk, self.unassigned.pk})
        self.assertEqual([row.pk for row in self.read(self.other)[1]], [self.foreign.pk])
        with self.assertRaises(TenantAccessDeniedError):
            self.read(Actor(self.operator.user_id, self.second.pk, "foundation-check"))
        self.assertFalse(Branch.objects.exists())

    def test_direct_requests_and_missing_permissions_are_denied(self) -> None:
        for gate in self.gates[1:]:
            with self.assertRaises(RoleTargetUnavailable):
                self.read(self.operator, Gate, gate.pk)
            with self.assertRaises(RoleTargetUnavailable):
                masters.save_master(self.operator, Gate, {"name": "Denied"}, gate.pk)
        with self.assertRaises(RoleAccessDenied):
            self.read(self.no_permission)
        self.assertFalse(Branch.objects.exists())

    def test_operator_can_update_assigned_gate_but_not_branch(self) -> None:
        updated = masters.save_master(self.operator, Gate, {"name": "Updated fixture"}, self.gates[0].pk)
        self.assertEqual(updated.name, "Updated fixture")
        with self.assertRaises(RoleAccessDenied):
            masters.save_master(self.operator, Branch, {"name": "Denied"}, self.assigned.pk)
        self.assertFalse(Branch.objects.exists())

    def test_database_rejects_cross_company_branch_reference(self) -> None:
        with tenant_context(actor_id=self.operator.user_id, tenant_id=self.first.pk):
            with self.assertRaises(IntegrityError), transaction.atomic():
                Gate.objects.create(tenant=self.first, branch=self.foreign, code="invalid",
                                    name="Invalid fixture", kind="main", direction="both")
        self.assertFalse(Branch.objects.exists())

    def import_rows(self, *changes: dict[str, str]) -> list[EmployeeImportRow]:
        with tenant_context(actor_id=self.operator.user_id, tenant_id=self.first.pk):
            Department.objects.create(tenant=self.first, branch=self.assigned, code="ops", name="Operations")
            Designation.objects.create(tenant=self.first, code="host", name="Host")
        base = dict(name="Fixture Employee", code="employee", branch_code="assigned", department_code="ops",
                    designation_code="host", email="fixture@example.org", mobile="5550100",
                    is_host="true", status="active", is_active="true")
        return [EmployeeImportRow(number, base | data) for number, data in enumerate(changes, start=2)]

    def test_employee_import_rejects_every_duplicate_and_invalid_row(self) -> None:
        rows = self.import_rows({"code": "duplicate"}, {"code": "DUPLICATE"},
                                {"code": "invalid-email", "email": "bad"}, {"code": "valid", "status": "ACTIVE"})
        with patch.object(masters, "capacity", return_value=10):
            result = masters.import_employees(self.operator, rows)
        self.assertEqual((result["total"], result["created"], result["rejected"]), (4, 1, 3))
        self.assertEqual([item["row"] for item in result["errors"]], [2, 3, 4])
        with tenant_context(actor_id=self.operator.user_id, tenant_id=self.first.pk):
            self.assertEqual(list(Employee.objects.values_list("code", flat=True)), ["valid"])
            self.assertEqual(Employee.objects.get().status, "active")

    def test_employee_import_never_overwrites_existing_code_on_retry(self) -> None:
        rows = self.import_rows({"code": "original"})
        with patch.object(masters, "capacity", return_value=10):
            self.assertEqual(masters.import_employees(self.operator, rows)["created"], 1)
            changed = [EmployeeImportRow(2, rows[0].fields | {"code": "ORIGINAL", "name": "Do not overwrite"})]
            result = masters.import_employees(self.operator, changed)
        self.assertEqual((result["created"], result["rejected"]), (0, 1))
        self.assertIn("code", result["errors"][0]["errors"])
        with tenant_context(actor_id=self.operator.user_id, tenant_id=self.first.pk):
            self.assertEqual(Employee.objects.get().name, "Fixture Employee")

    def test_employee_import_rejects_unassigned_and_foreign_references(self) -> None:
        rows = self.import_rows({"code": "unassigned", "branch_code": "unassigned"},
                                {"code": "foreign", "branch_code": "foreign"},
                                {"code": "unknown-role", "designation_code": "missing"})
        with patch.object(masters, "capacity", return_value=10):
            result = masters.import_employees(self.operator, rows)
        self.assertEqual((result["created"], result["rejected"]), (0, 3))
        self.assertIn("branch_code", result["errors"][0]["errors"])
        self.assertIn("branch_code", result["errors"][1]["errors"])
        self.assertIn("designation_code", result["errors"][2]["errors"])

    def test_employee_import_preserves_capacity_and_row_savepoints(self) -> None:
        rows = self.import_rows({"code": "first"}, {"code": "over-limit"})
        with patch.object(masters, "capacity", return_value=1):
            result = masters.import_employees(self.operator, rows)
        self.assertEqual((result["created"], result["rejected"]), (1, 1))
        with tenant_context(actor_id=self.operator.user_id, tenant_id=self.first.pk):
            self.assertEqual(list(Employee.objects.values_list("code", flat=True)), ["first"])

    def test_employee_import_rechecks_permission_and_company(self) -> None:
        rows = self.import_rows({"code": "denied"})
        with self.assertRaises(RoleAccessDenied):
            masters.import_employees(self.no_permission, rows)
        with self.assertRaises(TenantAccessDeniedError):
            masters.import_employees(Actor(self.operator.user_id, self.second.pk, "test"), rows)
        self.assertFalse(Employee.objects.exists())

    def test_employee_import_unexpected_failure_rolls_back_whole_batch(self) -> None:
        rows = self.import_rows({"code": "first"}, {"code": "second"})
        original = masters._audit
        calls = 0

        def audit(*args):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise RuntimeError("Synthetic audit failure")
            original(*args)

        with patch.object(masters, "capacity", return_value=10), patch.object(masters, "_audit", side_effect=audit):
            with self.assertRaises(RuntimeError):
                masters.import_employees(self.operator, rows)
        with tenant_context(actor_id=self.operator.user_id, tenant_id=self.first.pk):
            self.assertFalse(Employee.objects.exists())

    def test_employee_import_http_round_trip_with_postgres(self) -> None:
        from django.core.cache import cache
        from rest_framework.test import APIClient
        from src.user_app.models import User
        from ..constants import EMPLOYEE_IMPORT_COLUMNS
        from .test_employee_import import csv_file

        cache.clear()
        self.addCleanup(cache.clear)
        rows = self.import_rows({"code": "accepted"}, {"code": "bad-email", "email": "invalid"})
        headers = ["Full Name", "Employee Code", "Branch Code", "Department Code", "Designation Code",
                   "Work Email", "Mobile Number", "Visitor Host", "Employment Status", "Active"]
        csv = "\ufeffsep=;\r\n" + csv_file(
            [[row.fields[column] for column in EMPLOYEE_IMPORT_COLUMNS] for row in rows],
            header=headers, delimiter=";",
        )
        client = APIClient()
        client.force_authenticate(User(pk=self.operator.user_id, email="fixture@example.org"))
        with patch.object(masters, "capacity", return_value=10):
            response = client.post(f"/api/v1/tenants/{self.first.pk}/employees/import/", {"csv": csv}, format="json")
        self.assertEqual(response.status_code, 200)
        result = response.json()["data"]
        self.assertEqual((result["created"], result["rejected"]), (1, 1))
        self.assertEqual(result["errors"][0]["row"], 4)
        self.assertIn("email", result["errors"][0]["errors"])
        with tenant_context(actor_id=self.operator.user_id, tenant_id=self.first.pk):
            self.assertEqual(list(Employee.objects.values_list("code", flat=True)), ["accepted"])

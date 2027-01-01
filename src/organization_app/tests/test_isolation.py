"""Organization and gate isolation between two real companies on PostgreSQL."""

from django.db import DatabaseError, IntegrityError, connection, transaction

from src.gate_app.models import Gate
from src.role_app.enums import Permission
from src.tenant_app.tests.companies import Company, CompanyTestCase, scope

from ..models import Branch, BranchAccess, Department, Designation, Employee, MasterEvent
from ..services.masters import save_master

MASTERS = (Branch, Department, Designation, Employee, Gate)
ROUTES = {
    "branches": Branch, "departments": Department, "designations": Designation,
    "employees": Employee, "gates": Gate,
}


class OrganizationIsolationTests(CompanyTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.mine = self.masters(self.first)
        self.foreign = self.masters(self.second)

    def masters(self, company: Company) -> dict:
        def save(model, **fields):
            return save_master(company.actor, model, {"code": "main", "name": "Main", **fields}, None)

        branch = save(Branch, kind="plant", address="1 Test Street")
        department = save(Department, branch_id=branch.pk)
        designation = save(Designation)
        return {
            Branch: branch, Department: department, Designation: designation,
            Employee: save(Employee, **self.employee(branch, department, designation)),
            Gate: save(Gate, branch_id=branch.pk, kind="main", direction="both"),
        }

    @staticmethod
    def employee(branch: Branch, department: Department, designation: Designation) -> dict:
        return {
            "branch_id": branch.pk, "department_id": department.pk, "designation_id": designation.pk,
            "email": "employee@example.com", "mobile": "+10000000000", "is_host": True, "status": "active",
        }

    def test_no_scope_reads_nothing(self) -> None:
        for model in (*MASTERS, BranchAccess, MasterEvent):
            self.assertFalse(model.objects.exists(), model.__name__)

    def test_scope_hides_and_protects_the_other_company(self) -> None:
        with scope(actor_id=self.first.admin.pk, tenant_id=self.first.tenant_id):
            for model in MASTERS:
                with self.subTest(model.__name__):
                    self.assertEqual(model.objects.get().pk, self.mine[model].pk)
                    target = model.objects.filter(pk=self.foreign[model].pk)
                    self.assertEqual(target.update(name="Taken"), 0)
                    self.assertEqual(target._raw_delete("default"), 0)
        for model in MASTERS:
            with self.subTest(model.__name__), self.assertRaisesMessage(DatabaseError, "row-level security"):
                with scope(actor_id=self.first.admin.pk, tenant_id=self.first.tenant_id):
                    model.objects.filter(pk=self.mine[model].pk).update(tenant_id=self.second.tenant_id)

    def test_foreign_keys_reject_related_records_of_the_other_company(self) -> None:
        changes = [
            (Department, "branch_id", Branch), (Gate, "branch_id", Branch), (Employee, "branch_id", Branch),
            (Employee, "department_id", Department), (Employee, "designation_id", Designation),
        ]
        for model, field, related in changes:
            with self.subTest(f"{model.__name__}.{field}"), self.assertRaises(IntegrityError):
                with scope(actor_id=self.first.admin.pk, tenant_id=self.first.tenant_id):
                    model.objects.filter(pk=self.mine[model].pk).update(**{field: self.foreign[related].pk})
        for user, branch in ((self.second.admin, self.mine[Branch]), (self.first.admin, self.foreign[Branch])):
            with self.assertRaises(IntegrityError):
                with scope(actor_id=self.first.admin.pk, tenant_id=self.first.tenant_id):
                    BranchAccess.objects.create(tenant_id=self.first.tenant_id, user=user, branch_id=branch.pk)

    def test_events_are_insert_only_and_bound_to_the_actor(self) -> None:
        def event(**changes):
            return MasterEvent.objects.create(**{
                "tenant_id": self.first.tenant_id, "actor_id": self.first.admin.pk, "resource": "branch",
                "target_id": self.mine[Branch].pk, "operation": "update", "request_id": "test", **changes,
            })

        with scope(actor_id=self.first.admin.pk, tenant_id=self.first.tenant_id):
            event()
            self.assertFalse(MasterEvent.objects.exists())
            self.assertEqual(MasterEvent.objects.update(operation="changed"), 0)
            self.assertEqual(MasterEvent.objects.all()._raw_delete("default"), 0)
        for changes in ({"actor_id": self.second.admin.pk}, {"tenant_id": self.second.tenant_id}):
            with self.assertRaisesMessage(DatabaseError, "row-level security"):
                with scope(actor_id=self.first.admin.pk, tenant_id=self.first.tenant_id):
                    event(**changes)

    def test_api_returns_404_for_every_foreign_record(self) -> None:
        for route, model in ROUTES.items():
            with self.subTest(route):
                path = f"{route}/{self.foreign[model].pk}/"
                self.assertStatus(self.api("get", self.first.actor, path), 404)
                self.assertStatus(self.api("patch", self.first.actor, path, {"name": "Taken"}), 404)
                self.assertStatus(self.api("delete", self.first.actor, path), 404)
                self.assertStatus(self.api("get", self.first.actor, f"{route}/", tenant_id=self.second.tenant_id), 404)
                listed = self.api("get", self.first.actor, f"{route}/")
                self.assertStatus(listed, 200)
                self.assertEqual([row["id"] for row in listed.json()["data"]["results"]], [str(self.mine[model].pk)])
        with scope(tenant_id=self.second.tenant_id):
            for model in MASTERS:
                row = model.objects.get()
                self.assertEqual((row.name, row.is_active), ("Main", True))

    def test_list_returns_active_and_inactive_records_unless_filtered(self) -> None:
        gate = self.mine[Gate]
        self.assertStatus(self.api("delete", self.first.actor, f"gates/{gate.pk}/"), 200)
        save_master(self.first.actor, Gate, {
            "code": "side", "name": "Side", "branch_id": gate.branch_id, "kind": "main", "direction": "both",
        }, None)
        for query, expected in (("", 2), ("?active=true", 1), ("?active=false", 1)):
            with self.subTest(query):
                self.assertEqual(self.api("get", self.first.actor, "gates/" + query).json()["data"]["count"], expected)

    def test_api_returns_404_for_foreign_related_ids(self) -> None:
        related = {"branch_id": Branch, "department_id": Department, "designation_id": Designation}
        for field, model in related.items():
            body = {field: str(self.foreign[model].pk)}
            response = self.api("patch", self.first.actor, f"employees/{self.mine[Employee].pk}/", body)
            self.assertStatus(response, 404)
        body = {"branch_id": str(self.foreign[Branch].pk)}
        self.assertStatus(self.api("patch", self.first.actor, f"gates/{self.mine[Gate].pk}/", body), 404)
        body = {"code": "other", "name": "Other", **body}
        self.assertStatus(self.api("post", self.first.actor, "departments/", body), 404)

    def test_branch_user_is_limited_to_assigned_branches(self) -> None:
        other = save_master(self.first.actor, Branch, {
            "code": "other", "name": "Other", "kind": "office", "address": "2 Test Street",
        }, None)
        gate = save_master(self.first.actor, Gate, {
            "code": "other", "name": "Other", "branch_id": other.pk, "kind": "main", "direction": "both",
        }, None)
        user = self.member(self.first, "guard", Permission.BRANCH)
        self.assertEqual(self.api("get", user, "gates/").json()["data"]["count"], 0)

        access = f"branches/{self.mine[Branch].pk}/access/"
        body = {"email": "guard@example.com", "grant": True}
        self.assertStatus(self.api("post", user, access, body), 403)
        self.assertStatus(self.api("post", self.first.actor, access, body), 200)
        rows = self.api("get", user, "gates/").json()["data"]["results"]
        self.assertEqual([row["id"] for row in rows], [str(self.mine[Gate].pk)])
        self.assertStatus(self.api("get", user, f"gates/{gate.pk}/"), 404)
        self.assertStatus(self.api("patch", user, f"gates/{gate.pk}/", {"name": "Taken"}), 404)
        move = {"branch_id": str(other.pk)}
        self.assertStatus(self.api("patch", user, f"gates/{self.mine[Gate].pk}/", move), 404)
        self.assertStatus(self.api("patch", user, f"branches/{self.mine[Branch].pk}/", {"name": "Taken"}), 403)

        self.assertStatus(self.api("post", self.first.actor, access, {**body, "grant": False}), 200)
        self.assertEqual(self.api("get", user, "gates/").json()["data"]["count"], 0)

    def test_branch_access_rejects_foreign_branch_and_member(self) -> None:
        self.member(self.first, "guard", Permission.BRANCH)
        body = {"email": "guard@example.com", "grant": True}
        self.assertStatus(self.api("post", self.first.actor, f"branches/{self.foreign[Branch].pk}/access/", body), 404)
        body = {"email": self.second.admin.email, "grant": True}
        self.assertStatus(self.api("post", self.first.actor, f"branches/{self.mine[Branch].pk}/access/", body), 404)

    def test_member_without_permission_is_denied(self) -> None:
        user = self.member(self.first, "viewer", Permission.VIEW)
        for route in (*ROUTES, "dashboard"):
            self.assertStatus(self.api("get", user, f"{route}/"), 403)

    def test_codes_conflict_only_inside_one_company_and_limits_apply(self) -> None:
        def create(code):
            return self.api("post", self.first.actor, "branches/", {
                "code": code, "name": "Branch", "kind": "office", "address": "3 Test Street",
            })

        self.assertStatus(create("MAIN"), 409)
        for code in ("two", "three"):
            self.assertStatus(create(code), 201)
        self.assertStatus(create("four"), 409)
        with scope(tenant_id=self.first.tenant_id):
            self.assertEqual(Branch.objects.count(), self.plan.branch_limit)

    def test_branch_list_capacity_is_company_wide_even_with_no_search_matches(self) -> None:
        response = self.api("get", self.first.actor, "branches/?search=does-not-exist")
        self.assertStatus(response, 200)
        data = response.json()["data"]
        self.assertEqual(data["results"], [])
        self.assertEqual(data["branch_capacity"], {
            "tenant_id": str(self.first.tenant_id), "active_count": 1, "limit": self.plan.branch_limit,
        })

    def test_department_list_returns_selected_branch_label(self) -> None:
        response = self.api("get", self.first.actor, "departments/")
        self.assertStatus(response, 200)
        row = response.json()["data"]["results"][0]
        branch = self.mine[Branch]
        self.assertEqual(row["branch_id"], str(branch.pk))
        self.assertEqual(row["branch_name"], branch.name)
        self.assertEqual(row["branch_code"], branch.code)

    def test_employee_capacity_counts_own_company_despite_search(self) -> None:
        response = self.api("get", self.first.actor, "employees/?search=does-not-exist")
        self.assertStatus(response, 200)
        data = response.json()["data"]
        self.assertEqual(data["results"], [])
        self.assertEqual(data["employee_capacity"], {
            "tenant_id": str(self.first.tenant_id), "active_count": 1,
            "limit": self.plan.employee_limit, "status": "available",
        })

    def test_gate_capacity_counts_own_company_despite_search(self) -> None:
        response = self.api("get", self.first.actor, "gates/?search=does-not-exist")
        self.assertStatus(response, 200)
        data = response.json()["data"]
        self.assertEqual(data["results"], [])
        self.assertEqual(data["gate_capacity"], {
            "tenant_id": str(self.first.tenant_id), "active_count": 1,
            "limit": self.plan.gate_limit, "status": "available",
        })

    def test_dashboard_counts_only_the_own_company(self) -> None:
        data = self.api("get", self.first.actor, "dashboard/").json()["data"]
        self.assertEqual(set(data["counts"].values()), {1})

    def test_inactive_row_security_returns_503(self) -> None:
        with connection.cursor() as cursor:
            cursor.execute("ALTER TABLE gate_app_gate DISABLE ROW LEVEL SECURITY")
        try:
            self.assertStatus(self.api("get", self.first.actor, "branches/"), 503)
        finally:
            with transaction.atomic(), connection.cursor() as cursor:
                cursor.execute("ALTER TABLE gate_app_gate ENABLE ROW LEVEL SECURITY")

"""Role isolation between two real companies on PostgreSQL."""

from uuid import uuid4

from django.db import DatabaseError, IntegrityError, connection, transaction

from src.tenant_app.models import Membership
from src.tenant_app.tests.companies import CompanyTestCase, scope

from ..enums import Permission, RoleAction
from ..models import Assignment, Role, RoleEvent, RolePermission
from ..services.access import create_role


class RoleIsolationTests(CompanyTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.role = create_role(self.first.actor, name="Auditor", permissions={Permission.VIEW})
        self.foreign = create_role(self.second.actor, name="Auditor", permissions={Permission.VIEW})

    def test_no_scope_reads_nothing(self) -> None:
        for model in (Role, RolePermission, Assignment, RoleEvent):
            self.assertFalse(model.objects.exists(), model.__name__)

    def test_scope_hides_the_other_company_without_an_orm_filter(self) -> None:
        with scope(actor_id=self.first.admin.pk, tenant_id=self.first.tenant_id):
            self.assertEqual(set(Role.objects.values_list("tenant_id", flat=True)), {self.first.tenant_id})
            self.assertEqual(set(Assignment.objects.values_list("tenant_id", flat=True)), {self.first.tenant_id})
            self.assertFalse(RolePermission.objects.filter(role_id=self.foreign.pk).exists())
            self.assertEqual(Role.objects.filter(pk=self.foreign.pk).update(name="Taken"), 0)
            self.assertEqual(RolePermission.objects.filter(role_id=self.foreign.pk).delete()[0], 0)

    def test_scope_cannot_write_into_the_other_company(self) -> None:
        writes = {
            "role": lambda: Role.objects.create(tenant_id=self.second.tenant_id, name="Planted"),
            "permission": lambda: RolePermission.objects.create(role_id=self.foreign.pk, code=Permission.ASSIGN),
            "assignment": lambda: Assignment.objects.create(
                tenant_id=self.second.tenant_id, role_id=self.foreign.pk, user=self.first.admin
            ),
            "move": lambda: Role.objects.filter(pk=self.role.pk).update(tenant_id=self.second.tenant_id),
        }
        for name, write in writes.items():
            with self.subTest(name), self.assertRaisesMessage(DatabaseError, "row-level security"):
                with scope(actor_id=self.first.admin.pk, tenant_id=self.first.tenant_id):
                    write()

    def test_foreign_keys_reject_mixed_company_assignments(self) -> None:
        for user, role in ((self.first.admin, self.foreign), (self.second.admin, self.role)):
            with self.assertRaises(IntegrityError):
                with scope(actor_id=self.first.admin.pk, tenant_id=self.first.tenant_id):
                    Assignment.objects.create(tenant_id=self.first.tenant_id, role_id=role.pk, user=user)

    def test_events_are_insert_only_and_bound_to_the_actor(self) -> None:
        def event(**changes):
            return RoleEvent.objects.create(**{
                "tenant_id": self.first.tenant_id, "role_id": self.role.pk, "actor_id": self.first.admin.pk,
                "action": RoleAction.CREATE, "request_id": "test", **changes,
            })

        with scope(actor_id=self.first.admin.pk, tenant_id=self.first.tenant_id):
            event()
            self.assertFalse(RoleEvent.objects.exists())
            self.assertEqual(RoleEvent.objects.update(request_id="changed"), 0)
            self.assertEqual(RoleEvent.objects.all()._raw_delete("default"), 0)
        for changes in ({"actor_id": self.second.admin.pk}, {"tenant_id": self.second.tenant_id}):
            with self.assertRaisesMessage(DatabaseError, "row-level security"):
                with scope(actor_id=self.first.admin.pk, tenant_id=self.first.tenant_id):
                    event(**changes)

    def test_only_assigners_can_look_up_other_members(self) -> None:
        viewer = self.member(self.first, "viewer", Permission.VIEW)
        for user_id, expected in ((viewer.user_id, 1), (self.first.admin.pk, 2)):
            with scope(actor_id=user_id, tenant_id=self.first.tenant_id):
                self.assertEqual(Membership.objects.count(), expected)

    def test_api_hides_the_other_company(self) -> None:
        actor = self.first.actor
        for target in (self.second.tenant_id, uuid4()):
            self.assertStatus(self.api("get", actor, "roles/", tenant_id=target), 404)
            self.assertStatus(self.api("get", actor, "permissions/", tenant_id=target), 404)
            body = {"name": "Planted", "permissions": [Permission.VIEW]}
            self.assertStatus(self.api("post", actor, "roles/", body, tenant_id=target), 404)
        listed = self.api("get", actor, "roles/")
        self.assertStatus(listed, 200)
        ids = {row["id"] for row in listed.json()["data"]["results"]}
        self.assertIn(str(self.role.pk), ids)
        self.assertNotIn(str(self.foreign.pk), ids)

    def test_api_rejects_foreign_role_and_foreign_member(self) -> None:
        colleague = self.member(self.first, "colleague")
        email = "colleague@example.com"
        for action in ("grant", "revoke"):
            foreign_role = self.api("post", self.first.actor, f"roles/{self.foreign.pk}/{action}/", {"email": email})
            foreign_user = self.api(
                "post", self.first.actor, f"roles/{self.role.pk}/{action}/", {"email": self.second.admin.email}
            )
            self.assertStatus(foreign_role, 404)
            self.assertStatus(foreign_user, 404)
        for _ in range(2):
            self.assertStatus(self.api("post", self.first.actor, f"roles/{self.role.pk}/grant/", {"email": email}), 200)
        with scope(tenant_id=self.first.tenant_id):
            self.assertEqual(Assignment.objects.filter(user_id=colleague.user_id).count(), 1)

    def test_api_denies_missing_permission_and_escalation(self) -> None:
        viewer = self.member(self.first, "viewer", Permission.VIEW)
        creator = self.member(self.first, "creator", Permission.CREATE)
        body = {"name": "New role", "permissions": [Permission.ASSIGN]}
        self.assertStatus(self.api("post", viewer, "roles/", body), 403)
        self.assertStatus(self.api("post", creator, "roles/", body), 403)
        self.assertStatus(self.api("get", creator, "roles/"), 403)

    def test_same_name_conflicts_only_inside_one_company(self) -> None:
        body = {"name": " AUDITOR ", "permissions": [Permission.VIEW]}
        self.assertStatus(self.api("post", self.first.actor, "roles/", body), 409)
        with scope(tenant_id=self.first.tenant_id):
            self.assertEqual(Role.objects.filter(name__iexact="auditor").count(), 1)

    def test_inactive_row_security_returns_503(self) -> None:
        with connection.cursor() as cursor:
            cursor.execute("ALTER TABLE role_app_role DISABLE ROW LEVEL SECURITY")
        try:
            self.assertStatus(self.api("get", self.first.actor, "roles/"), 503)
        finally:
            with transaction.atomic(), connection.cursor() as cursor:
                cursor.execute("ALTER TABLE role_app_role ENABLE ROW LEVEL SECURITY")

"""Permission, route and service boundaries without database setup."""

from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from django.test import SimpleTestCase
from rest_framework.test import APIClient

from src.user_app.models import User

from ..enums import Permission, SystemRole
from ..exception import RoleAccessDenied, RoleConflict, RoleTargetUnavailable
from ..models import Role, RolePermission
from ..permissions import require_delegable, require_permission
from ..services import access

SERVICE = "src.role_app.services.access."


class RoleTests(SimpleTestCase):
    def setUp(self) -> None:
        self.user = User(email="actor@example.org", is_superuser=True)
        self.actor = access.Actor(self.user.pk, uuid4(), "test")
        self.base = f"/api/v1/tenants/{self.actor.tenant_id}/"
        self.roles = self.base + "roles/"
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_anonymous_denied(self) -> None:
        self.client = APIClient()
        self.assertEqual(self.client.get(self.roles).status_code, 401)

    def test_permissions_bound_to_actor_and_route(self) -> None:
        with patch(SERVICE + "effective_permissions", return_value=["roles.view"]) as read:
            response = self.client.get(self.base + "permissions/", {"tenant_id": uuid4()})
        actor = read.call_args.args[0]
        self.assertEqual(actor.user_id, self.user.pk)
        self.assertEqual(actor.tenant_id, self.actor.tenant_id)
        self.assertEqual(response.json()["data"]["tenant_id"], str(actor.tenant_id))
        self.assertIn("no-store", response["Cache-Control"])

    def test_deny_by_default(self) -> None:
        for action in Permission:
            with self.assertRaises(RoleAccessDenied):
                require_permission(set(), action)
        with patch(SERVICE + "list_roles", side_effect=RoleAccessDenied):
            self.assertEqual(self.client.get(self.roles).status_code, 403)

    def test_no_privilege_amplification(self) -> None:
        for codes in (set(), {"roles.assign"}, {"unknown.action"}):
            with self.assertRaises(RoleAccessDenied):
                require_delegable({"roles.view"}, codes)
        require_delegable({"roles.view"}, {"roles.view"})

    def test_reject_scope_overrides_and_system_names(self) -> None:
        valid = {"name": "Reader", "permissions": ["roles.view"]}
        for extra in (
            {"system_key": "client_admin"}, {"tenant_id": str(uuid4())},
            {"name": "CLIENT SUPER ADMIN"}, {"permissions": []},
            {"permissions": ["unknown"]}, {"branch_id": str(uuid4())},
        ):
            response = self.client.post(self.roles, valid | extra, format="json")
            self.assertEqual(response.status_code, 400)

    def test_duplicate_name(self) -> None:
        with patch(SERVICE + "create_role", side_effect=RoleConflict):
            response = self.client.post(
                self.roles, {"name": "Reader", "permissions": ["roles.view"]}, format="json"
            )
        self.assertEqual(response.status_code, 409)

    def test_assignment_path_controls_action(self) -> None:
        for action in ("grant", "revoke"):
            with patch(SERVICE + "change_assignment") as change:
                response = self.client.post(
                    f"{self.roles}{uuid4()}/{action}/", {"email": "member@example.org"}, format="json"
                )
            self.assertEqual(response.status_code, 200)
            self.assertEqual(change.call_args.kwargs["revoke"], action == "revoke")

    def test_foreign_or_missing_target_hidden(self) -> None:
        with patch(SERVICE + "change_assignment", side_effect=RoleTargetUnavailable):
            response = self.client.post(
                f"{self.roles}{uuid4()}/grant/", {"email": "other@example.org"}, format="json"
            )
        self.assertEqual(response.status_code, 404)

    def test_system_role_protected(self) -> None:
        role = Role(system_key=SystemRole.ADMIN)
        with (
            patch(SERVICE + "authorized", return_value=nullcontext(set(Permission.values))),
            patch(SERVICE + "roles_for") as roles,
        ):
            roles.return_value.filter.return_value.first.return_value = role
            with self.assertRaises(RoleAccessDenied):
                access.change_assignment(
                    self.actor, role_id=role.id, email="member@example.org", revoke=False
                )

    def test_self_assignment_denied(self) -> None:
        with (
            patch(SERVICE + "authorized", return_value=nullcontext(set(Permission.values))),
            patch(SERVICE + "roles_for") as roles,
            patch(SERVICE + "active_member_id", return_value=self.user.pk),
        ):
            role = roles.return_value.filter.return_value.first.return_value
            role.system_key = ""
            role.grants.all.return_value = [RolePermission(code=Permission.VIEW)]
            with self.assertRaises(RoleAccessDenied):
                access.change_assignment(
                    self.actor, role_id=uuid4(), email=self.user.email, revoke=False
                )

    def test_create_only_accepts_named_capabilities(self) -> None:
        role = Role(name="Reader")
        role = SimpleNamespace(id=role.pk, name=role.name, system_key="", grants=[RolePermission(code=Permission.VIEW)])
        with patch(SERVICE + "create_role", return_value=role) as create:
            response = self.client.post(
                self.roles, {"name": "Reader", "permissions": ["roles.view"]}, format="json"
            )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(set(create.call_args.kwargs["permissions"]), {"roles.view"})
        self.assertEqual(response.json()["data"]["permissions"], ["roles.view"])

    def test_assignment_is_idempotent_and_audits_only_on_change(self) -> None:
        target = uuid4()
        with (
            patch(SERVICE + "authorized", return_value=nullcontext(set(Permission.values))),
            patch(SERVICE + "roles_for") as roles,
            patch(SERVICE + "active_member_id", return_value=target),
            patch(SERVICE + "Assignment.objects.get_or_create") as save,
            patch(SERVICE + "RoleEvent.objects.create") as audit,
        ):
            role = roles.return_value.filter.return_value.first.return_value
            role.system_key = ""
            role.grants.all.return_value = [RolePermission(code=Permission.VIEW)]
            save.side_effect = [(None, True), (None, False)]
            role_id = uuid4()
            for _ in range(2):
                access.change_assignment(
                    self.actor, role_id=role_id, email="member@example.org", revoke=False
                )
            audit.assert_called_once()
            self.assertEqual(audit.call_args.kwargs["target_id"], target)
            self.assertEqual(audit.call_args.kwargs["tenant_id"], self.actor.tenant_id)

    def test_roles_bounded_and_scoped(self) -> None:
        with patch(SERVICE + "list_roles", return_value=(51, [])) as read:
            response = self.client.get(self.roles, {"page": 2, "page_size": 2000})
        self.assertEqual(response.json()["data"]["next"], self.roles + "?page=3")
        self.assertEqual(response.json()["data"]["previous"], self.roles + "?page=1")
        self.assertEqual(read.call_args.kwargs, {"limit": 25, "offset": 25})

    def test_rls_failure_prevents_permission_lookup(self) -> None:
        with (
            patch(SERVICE + "tenant_context", return_value=nullcontext()),
            patch(SERVICE + "connection") as db,
            patch(SERVICE + "permissions_for") as lookup,
        ):
            db.cursor.return_value.__enter__.return_value.fetchone.return_value = (True, True, False, True)
            response = self.client.get(self.base + "permissions/")
        self.assertEqual(response.status_code, 503)
        lookup.assert_not_called()

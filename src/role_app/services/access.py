"""Authorize every operation against fresh membership and role data."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from uuid import UUID

from django.db import DatabaseError, IntegrityError, connection

from src.tenant_app.exception import IsolationUnavailableError
from src.tenant_app.selectors.tenants import active_member_id
from src.tenant_app.services.context import tenant_context

from ..constants import SYSTEM_ROLE_GRANTS
from ..enums import Permission, RoleAction
from ..exception import RoleAccessDenied, RoleConflict, RoleTargetUnavailable
from ..models import Assignment, Role, RoleEvent, RolePermission
from ..permissions import require_delegable, require_permission
from ..selectors.access import permissions_for, roles_for


@dataclass(frozen=True)
class Actor:
    user_id: UUID
    tenant_id: UUID
    request_id: str


@contextmanager
def authorized(actor: Actor, permission: Permission | None = None, *, write: bool = False) -> Iterator[set[str]]:
    """Serialize administrative changes for one tenant before checking grants."""
    with tenant_context(actor_id=actor.user_id, tenant_id=actor.tenant_id):
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """SELECT row_security_active(to_regclass('role_app_role')),
                              row_security_active(to_regclass('role_app_rolepermission')),
                              row_security_active(to_regclass('role_app_assignment')),
                              row_security_active(to_regclass('role_app_roleevent'))"""
                )
                if not all(cursor.fetchone()):
                    raise IsolationUnavailableError
                if write:
                    cursor.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
                                   [str(actor.tenant_id)])
            grants = permissions_for(tenant_id=actor.tenant_id, actor_id=actor.user_id)
            if permission:
                require_permission(grants, permission)
            yield grants
        except DatabaseError as exc:
            raise IsolationUnavailableError from exc


def effective_permissions(actor: Actor) -> list[str]:
    with authorized(actor) as grants:
        return sorted(grants)


def list_roles(actor: Actor, *, offset: int, limit: int) -> tuple[int, list[Role]]:
    with authorized(actor, Permission.VIEW):
        roles = roles_for(actor.tenant_id)
        return roles.count(), list(roles[offset:offset + limit])


def _record(actor: Actor, role: Role, action: RoleAction, target: UUID | None = None) -> None:
    RoleEvent.objects.create(
        tenant_id=actor.tenant_id, actor_id=actor.user_id, target_id=target,
        role=role, action=action, request_id=actor.request_id,
    )


def create_role(actor: Actor, *, name: str, permissions: set[str]) -> Role:
    with authorized(actor, Permission.CREATE, write=True) as granted:
        permissions = set(permissions)
        if name.strip().casefold() in {key.label.casefold() for key in SYSTEM_ROLE_GRANTS}:
            raise RoleAccessDenied
        require_delegable(granted, permissions)
        try:
            role = Role.objects.create(tenant_id=actor.tenant_id, name=name)
        except IntegrityError as exc:
            if getattr(getattr(exc.__cause__, "diag", None), "constraint_name", None) == "role_name_in_tenant":
                raise RoleConflict from exc
            raise
        RolePermission.objects.bulk_create([
            RolePermission(role=role, code=code) for code in sorted(permissions)
        ])
        _record(actor, role, RoleAction.CREATE)
        return roles_for(actor.tenant_id).get(pk=role.pk)


def change_assignment(actor: Actor, *, role_id: UUID, email: str, revoke: bool) -> None:
    """Make grants and revocations idempotent. Never change protected roles."""
    with authorized(actor, Permission.ASSIGN, write=True) as granted:
        role = roles_for(actor.tenant_id).filter(pk=role_id).first()
        if not role:
            raise RoleTargetUnavailable
        if role.system_key:
            raise RoleAccessDenied
        require_delegable(granted, {grant.code for grant in role.grants.all()})
        target = active_member_id(tenant_id=actor.tenant_id, email=email)
        if not target:
            raise RoleTargetUnavailable
        if target == actor.user_id:
            raise RoleAccessDenied
        match = {"tenant_id": actor.tenant_id, "role": role, "user_id": target}
        if revoke:
            changed, _ = Assignment.objects.filter(**match).delete()
        else:
            _, changed = Assignment.objects.get_or_create(**match)
        if changed:
            _record(actor, role, RoleAction.REVOKE if revoke else RoleAction.GRANT, target)

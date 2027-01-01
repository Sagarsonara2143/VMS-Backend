"""Explicit maintenance upgrade for an existing protected company administrator template."""

from src.role_app.enums import Permission, RoleAction, SystemRole
from src.role_app.exception import RoleAccessDenied, RoleTargetUnavailable
from src.role_app.models import Role, RoleEvent, RolePermission
from src.role_app.selectors.access import is_company_admin
from src.role_app.services.access import authorized


def enable_gate_administration(actor):
    with authorized(actor, Permission.ASSIGN, write=True):
        if not is_company_admin(tenant_id=actor.tenant_id, actor_id=actor.user_id):
            raise RoleAccessDenied
        role = Role.objects.filter(tenant_id=actor.tenant_id, system_key=SystemRole.ADMIN).first()
        if role is None:
            raise RoleTargetUnavailable
        _, changed = RolePermission.objects.get_or_create(role=role, code=Permission.GATE)
        if changed:
            RoleEvent.objects.create(tenant_id=actor.tenant_id, actor_id=actor.user_id, target_id=actor.user_id,
                                     role=role, action=RoleAction.GRANT, request_id=actor.request_id)
        return changed

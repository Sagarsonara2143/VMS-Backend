"""Trusted onboarding operation for a newly created company."""

from uuid import UUID

from django.db import connection

from src.tenant_app.exception import IsolationUnavailableError

from ..constants import SYSTEM_ROLE_GRANTS
from ..enums import RoleAction, SystemRole
from ..models import Assignment, Role, RolePermission
from .access import Actor, _record


def provision_client_admin(*, tenant_id: UUID, user_id: UUID, actor_id: UUID, request_id: str) -> None:
    """Create the protected template only in the provider's activation transaction."""
    with connection.cursor() as cursor:
        cursor.execute(
            """SELECT current_setting('vms.onboarding', true) = 'provider',
                      current_setting('vms.actor_id', true) = %s,
                      current_setting('vms.tenant_id', true) = %s,
                      row_security_active(to_regclass('role_app_role')),
                      row_security_active(to_regclass('role_app_rolepermission')),
                      row_security_active(to_regclass('role_app_assignment')),
                      row_security_active(to_regclass('role_app_roleevent'))""",
            [str(actor_id), str(tenant_id)],
        )
        if not all(cursor.fetchone()):
            raise IsolationUnavailableError
    actor = Actor(actor_id, tenant_id, request_id)
    template = SystemRole.ADMIN
    role = Role.objects.create(tenant_id=tenant_id, name=template.label, system_key=template)
    RolePermission.objects.bulk_create([
        RolePermission(role=role, code=code) for code in sorted(SYSTEM_ROLE_GRANTS[template])
    ])
    _record(actor, role, RoleAction.CREATE)
    Assignment.objects.create(tenant_id=tenant_id, user_id=user_id, role=role)
    _record(actor, role, RoleAction.GRANT, user_id)

"""Read the actor's current grants only inside an authorized tenant context."""

from uuid import UUID

from django.db.models import QuerySet

from ..constants import SYSTEM_ROLE_GRANTS
from ..enums import Permission, SystemRole
from ..models import Role, RolePermission


def permissions_for(*, tenant_id: UUID, actor_id: UUID) -> set[str]:
    rows = RolePermission.objects.filter(
        role__tenant_id=tenant_id,
        role__assignments__tenant_id=tenant_id,
        role__assignments__user_id=actor_id,
        code__in=Permission.values,
    ).values_list("role__system_key", "code").distinct()
    return {
        code for key, code in rows
        if not key or code in SYSTEM_ROLE_GRANTS.get(key, ())
    }


def roles_for(tenant_id: UUID) -> QuerySet[Role]:
    return Role.objects.filter(tenant_id=tenant_id).prefetch_related("grants").order_by("name", "id")


def is_company_admin(*, tenant_id: UUID, actor_id: UUID) -> bool:
    """Check the protected administrator assignment inside authorized tenant scope."""
    return Role.objects.filter(
        tenant_id=tenant_id, system_key=SystemRole.ADMIN,
        assignments__tenant_id=tenant_id, assignments__user_id=actor_id,
    ).exists()

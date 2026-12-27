"""Directory queries evaluated inside the tenant service's transaction."""

from uuid import UUID

from django.db.models import QuerySet

from ..enums import TenantStatus
from ..models import Tenant


def available_tenants(actor_id: UUID) -> QuerySet[Tenant]:
    """Apply eligibility and ownership even when database policies are active."""
    return Tenant.objects.filter(
        status=TenantStatus.ACTIVE,
        memberships__user_id=actor_id,
        memberships__is_active=True,
    ).only("id", "code", "name").order_by("name", "id")


def active_member_id(*, tenant_id: UUID, email: str) -> UUID | None:
    """Look up one existing member under the database's assignment policy."""
    from ..models import Membership

    return Membership.objects.filter(
        tenant_id=tenant_id, is_active=True, user__is_active=True, user__email=email.strip().lower()
    ).values_list("user_id", flat=True).first()

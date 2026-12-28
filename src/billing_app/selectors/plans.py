"""Only billing-owned evidence can authorize an activation."""

from uuid import UUID

from django.db.models import OuterRef, Exists, QuerySet
from django.utils import timezone

from ..models import PlanValidation, StripeCheckout


def valid_plans() -> QuerySet[PlanValidation]:
    now = timezone.now()
    return PlanValidation.objects.filter(
        validated_at__lte=now, valid_until__gt=now, revoked_at__isnull=True
    ).exclude(plan_reference="")


def plan_indicator():
    return Exists(valid_plans().filter(application_id=OuterRef("pk")))


def has_valid_plan(application_id: UUID) -> bool:
    return valid_plans().filter(application_id=application_id).exists()


def capacity(tenant_id: UUID, resource: str) -> int | None:
    """Read immutable purchased limits in the caller's tenant transaction."""
    field = {"branch": "branch_limit", "gate": "gate_limit", "employee": "employee_limit"}[resource]
    return StripeCheckout.objects.filter(
        tenant_id=tenant_id, closed=False, subscription_id__isnull=False,
        application_id__in=valid_plans().values("application_id"),
    ).values_list("plan__" + field, flat=True).first()

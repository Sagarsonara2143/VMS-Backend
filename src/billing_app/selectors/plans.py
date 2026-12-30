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
    return active_orders(tenant_id).values_list("plan__" + field, flat=True).first()


def active_orders(tenant_id: UUID) -> QuerySet[StripeCheckout]:
    return StripeCheckout.objects.filter(
        tenant_id=tenant_id, closed=False, subscription_id__isnull=False,
        application_id__in=valid_plans().values("application_id"),
    )


def purchased_plan(tenant_id: UUID) -> dict | None:
    """Return the current tenant's verified contract within administrator scope."""
    order = active_orders(tenant_id).select_related("plan").first()
    if order is None:
        return None
    evidence = valid_plans().filter(
        application_id=order.application_id, plan_reference=f"stripe:{order.pk}",
    ).first()
    if evidence is None:
        return None
    return {
        "terms": order.plan,
        "paid_through": evidence.paid_through,
        "valid_until": evidence.valid_until,
        "status": "grace" if evidence.paid_through and evidence.paid_through <= timezone.now() else "active",
    }

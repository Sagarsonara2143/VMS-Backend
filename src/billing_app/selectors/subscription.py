"""Summarize billing evidence after provider authorization."""

from uuid import UUID

from django.utils import timezone

from ..models import PlanValidation, StripeCheckout, TrialSubscription


def subscription(application_id: UUID) -> dict:
    paid = PlanValidation.objects.filter(pk=application_id).first()
    trial = None if paid else TrialSubscription.objects.select_related("plan").filter(pk=application_id).first()
    result = {"plan_code": None, "starts_at": None, "ends_at": None, "status": "pending"}
    if not paid and not trial:
        return result
    start = paid.validated_at if paid else trial.starts_at
    end = paid.valid_until if paid else trial.ends_at
    now = timezone.now()
    status = "active" if paid else "trial"
    if paid and paid.revoked_at:
        status = "revoked"
    elif start > now:
        status = "scheduled"
    elif end <= now:
        status = "expired"
    elif paid and paid.paid_through and paid.paid_through <= now:
        status = "grace"
    plan_code = trial.plan.code if trial else None
    if paid and paid.plan_reference.startswith("stripe:"):
        try:
            order_id = UUID(paid.plan_reference.removeprefix("stripe:"))
        except ValueError:
            order_id = None
        if order_id:
            plan_code = StripeCheckout.objects.filter(
                application_id=application_id, pk=order_id
            ).values_list("plan__code", flat=True).first()
    return {
        "paid_through": paid.paid_through if paid else None,
        "plan_code": plan_code,
        "starts_at": start, "ends_at": end, "status": status,
    }

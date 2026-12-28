"""Summarize billing evidence after provider authorization."""

from uuid import UUID

from django.utils import timezone

from ..models import PlanValidation, TrialSubscription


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
    return {
        "plan_code": trial.plan.code if trial else None,
        "starts_at": start, "ends_at": end, "status": status,
    }

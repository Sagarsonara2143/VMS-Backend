"""Only billing-owned evidence can authorize an activation."""

from uuid import UUID

from django.conf import settings
from django.db.models import OuterRef, Exists, QuerySet
from django.utils import timezone

from ..models import PlanValidation, TrialSubscription


def valid_plans() -> QuerySet[PlanValidation]:
    now = timezone.now()
    return PlanValidation.objects.filter(
        validated_at__lte=now, valid_until__gt=now, revoked_at__isnull=True
    ).exclude(plan_reference="")


def active_trials() -> QuerySet[TrialSubscription]:
    now = timezone.now()
    return TrialSubscription.objects.filter(starts_at__lte=now, ends_at__gt=now)


def plan_indicator():
    """A confirmed paid record supersedes any prior trial, including after revocation."""
    paid = Exists(valid_plans().filter(application_id=OuterRef("pk")))
    if not settings.BILLING_ENABLED:
        return paid
    evidence = Exists(PlanValidation.objects.filter(application_id=OuterRef("pk")))
    trial = Exists(active_trials().filter(application_id=OuterRef("pk")))
    return paid | (~evidence & trial)


def has_valid_plan(application_id: UUID) -> bool:
    if not settings.BILLING_ENABLED or PlanValidation.objects.filter(pk=application_id).exists():
        return valid_plans().filter(application_id=application_id).exists()
    return active_trials().filter(application_id=application_id).exists()

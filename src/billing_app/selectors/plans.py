"""Only billing-owned evidence can authorize an activation."""

from uuid import UUID

from django.db.models import OuterRef, Exists, QuerySet
from django.utils import timezone

from ..models import PlanValidation


def valid_plans() -> QuerySet[PlanValidation]:
    now = timezone.now()
    return PlanValidation.objects.filter(
        validated_at__lte=now, valid_until__gt=now, revoked_at__isnull=True
    ).exclude(plan_reference="")


def plan_indicator() -> Exists:
    """Expose only the validation result for each visible application."""
    return Exists(valid_plans().filter(application_id=OuterRef("pk")))


def has_valid_plan(application_id: UUID) -> bool:
    return valid_plans().filter(application_id=application_id).exists()

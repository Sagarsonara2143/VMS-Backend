"""Trial eligibility within a locked onboarding application."""

from datetime import timedelta
from uuid import UUID

from django.conf import settings
from django.utils import timezone

from src.user_app.models import User
from src.tenant_app.models import CompanyApplication

from ..exception import BillingConflict
from ..models import Plan, PlanValidation, TrialSubscription


def link_trial(*, application_id: UUID, tenant_id: UUID) -> None:
    """Bind the trial to its provisioned tenant inside the activation transaction."""
    if settings.BILLING_ENABLED:
        TrialSubscription.objects.filter(pk=application_id, tenant_id=None).update(tenant_id=tenant_id)


def start_trial(
    *, actor: User, application: CompanyApplication, plan_id: UUID, request_id: str
) -> tuple[TrialSubscription, bool]:
    """Called under billing_application with an exclusive lock."""
    existing = TrialSubscription.objects.select_related("plan").filter(pk=application.pk).first()
    if existing:
        if existing.plan_id != plan_id:
            raise BillingConflict
        return existing, False
    if application.tenant_id or PlanValidation.objects.filter(pk=application.pk).exists():
        raise BillingConflict
    plan = Plan.objects.filter(pk=plan_id, trial_days__gt=0).first()
    if not plan:
        raise BillingConflict
    now = timezone.now()
    return TrialSubscription.objects.create(
        application=application, plan=plan, created_by=actor, request_id=request_id,
        starts_at=now, ends_at=now + timedelta(days=plan.trial_days),
    ), True


def link_checkout(*, application_id: UUID, tenant_id: UUID) -> None:
    """Attach settled Checkout evidence during initial provisioning."""
    from ..models import StripeCheckout

    if settings.STRIPE_ENABLED:
        StripeCheckout.objects.filter(
            application_id=application_id, tenant_id=None, subscription_id__isnull=False
        ).update(tenant_id=tenant_id)

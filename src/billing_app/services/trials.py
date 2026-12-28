"""Attach historical billing records to a newly provisioned company."""

from uuid import UUID

from django.conf import settings

from ..models import TrialSubscription


def link_trial(*, application_id: UUID, tenant_id: UUID) -> None:
    """Bind the trial to its provisioned tenant inside the activation transaction."""
    if settings.BILLING_ENABLED:
        TrialSubscription.objects.filter(pk=application_id, tenant_id=None).update(tenant_id=tenant_id)


def link_checkout(*, application_id: UUID, tenant_id: UUID) -> None:
    """Attach settled Checkout evidence during initial provisioning."""
    from ..models import StripeCheckout

    if settings.STRIPE_ENABLED:
        StripeCheckout.objects.filter(
            application_id=application_id, tenant_id=None, subscription_id__isnull=False
        ).update(tenant_id=tenant_id)

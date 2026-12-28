"""Immutable start and end of the single onboarding trial."""

from django.conf import settings
from django.db import models

from .plan import Plan


class TrialSubscription(models.Model):
    application = models.OneToOneField(
        "tenant_app.CompanyApplication", primary_key=True, on_delete=models.PROTECT
    )
    tenant = models.OneToOneField("tenant_app.Tenant", null=True, on_delete=models.PROTECT)
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    request_id = models.CharField(max_length=64)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(ends_at__gt=models.F("starts_at")), name="billing_trial_period"
            ),
        ]

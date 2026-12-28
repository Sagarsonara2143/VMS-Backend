"""Platform billing evidence, writable only by the trusted billing integration."""

from django.db import models


class PlanValidation(models.Model):
    """The latest validation for an onboarding request, including renewals."""

    application = models.OneToOneField(
        "tenant_app.CompanyApplication", primary_key=True, on_delete=models.PROTECT
    )
    plan_reference = models.CharField(max_length=100)
    validated_at = models.DateTimeField()
    paid_through = models.DateTimeField(null=True)
    valid_until = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(valid_until__gt=models.F("validated_at"), plan_reference__regex=r"\S"),
                name="billing_valid_plan_period",
            ),
        ]

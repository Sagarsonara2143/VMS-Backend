"""Provider-owned payment attempts and replay receipts. No card or raw webhook data."""

from uuid import uuid4

from django.conf import settings
from django.db import models

from .plan import Plan


class StripeCheckout(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    application = models.ForeignKey("tenant_app.CompanyApplication", on_delete=models.PROTECT)
    tenant = models.ForeignKey("tenant_app.Tenant", null=True, on_delete=models.PROTECT)
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    session_id = models.CharField(max_length=255, unique=True, null=True)
    subscription_id = models.CharField(max_length=255, unique=True, null=True)
    customer_id = models.CharField(max_length=255, null=True)
    closed = models.BooleanField(default=False)
    revision = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["application"], condition=models.Q(closed=False), name="one_open_checkout"
            ),
        ]


class StripeReceipt(models.Model):
    event_id = models.CharField(max_length=255, primary_key=True)
    checkout = models.ForeignKey(StripeCheckout, on_delete=models.PROTECT)
    kind = models.CharField(max_length=80)
    received_at = models.DateTimeField(auto_now_add=True)

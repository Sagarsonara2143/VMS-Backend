"""Expose subscription status without payment references."""

from rest_framework import serializers

from common.serializers import StrictInput


class PlanSelection(StrictInput):
    plan_id = serializers.UUIDField()


class SubscriptionOutput(serializers.Serializer):
    stripe_enabled = serializers.BooleanField(default=False)
    status = serializers.ChoiceField(choices=["pending", "trial", "grace", "active", "expired", "revoked", "scheduled"])
    plan_code = serializers.CharField(allow_null=True)
    starts_at = serializers.DateTimeField(allow_null=True)
    paid_through = serializers.DateTimeField(allow_null=True, default=None)
    ends_at = serializers.DateTimeField(allow_null=True)


class PaymentAccess(StrictInput):
    payment_token = serializers.CharField(max_length=512)
    page = serializers.IntegerField(min_value=1, max_value=100000, default=1)


class CustomerSelection(PlanSelection):
    payment_token = serializers.CharField(max_length=512)

"""Expose subscription status without payment references."""

from rest_framework import serializers

from common.serializers import StrictInput


class TrialInput(StrictInput):
    plan_id = serializers.UUIDField()


class SubscriptionOutput(serializers.Serializer):
    status = serializers.ChoiceField(choices=["pending", "trial", "active", "expired", "revoked", "scheduled"])
    plan_code = serializers.CharField(allow_null=True)
    starts_at = serializers.DateTimeField(allow_null=True)
    ends_at = serializers.DateTimeField(allow_null=True)

"""Tenant dashboard response."""

from rest_framework import serializers

from src.billing_app.serializers.workspace import WorkspaceSubscription


class DashboardSerializer(serializers.Serializer):
    tenant_id = serializers.UUIDField()
    is_company_admin = serializers.BooleanField()
    counts = serializers.DictField(child=serializers.IntegerField(min_value=0))
    subscription = WorkspaceSubscription(allow_null=True)

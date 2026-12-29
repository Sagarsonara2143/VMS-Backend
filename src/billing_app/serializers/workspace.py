"""Purchased terms with no provider identifiers or platform publication fields."""

from rest_framework import serializers

from ..models import Plan


class PurchasedTerms(serializers.ModelSerializer):
    class Meta:
        model = Plan
        fields = (
            "name", "price", "currency", "cycle", "branch_limit", "gate_limit",
            "employee_limit", "monthly_visit_limit", "storage_gb",
        )


class WorkspaceSubscription(serializers.Serializer):
    terms = PurchasedTerms()
    status = serializers.CharField()
    paid_through = serializers.DateTimeField(allow_null=True)
    valid_until = serializers.DateTimeField()

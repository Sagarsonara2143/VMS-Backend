"""Public catalog fields and validation."""

from decimal import Decimal

from rest_framework import serializers

from common.serializers import StrictInput

from ..constants import STRIPE_CURRENCIES
from ..enums import Cycle, Module
from ..models import Plan


class PlanInput(StrictInput):
    code = serializers.RegexField(r"^[a-z0-9][a-z0-9_-]*$", max_length=40)
    name = serializers.CharField(max_length=100)
    price = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.01"), max_value=Decimal("999999.99"))
    currency = serializers.ChoiceField(choices=sorted(STRIPE_CURRENCIES))
    cycle = serializers.ChoiceField(choices=Cycle.choices)
    employee_limit = serializers.IntegerField(min_value=1, max_value=2147483647)
    gate_limit = serializers.IntegerField(min_value=1, max_value=2147483647)
    storage_gb = serializers.IntegerField(min_value=1, max_value=2147483647)
    grace_days = serializers.IntegerField(min_value=0, max_value=30, default=3)
    is_visible = serializers.BooleanField(default=False)
    is_available = serializers.BooleanField(default=True)
    featured = serializers.BooleanField(default=False)
    branch_limit = serializers.IntegerField(min_value=1, max_value=2147483647)
    monthly_visit_limit = serializers.IntegerField(min_value=1, max_value=2147483647)
    modules = serializers.MultipleChoiceField(choices=Module.choices, allow_empty=False)

    def validate(self, attrs: dict) -> dict:
        selected = attrs.pop("modules")
        return {**attrs, **{key: key in selected for key in Module.values}}


class PlanOutput(serializers.ModelSerializer):
    modules = serializers.SerializerMethodField()

    def get_modules(self, obj: Plan) -> list[str]:
        return [key for key in Module.values if getattr(obj, key)]

    class Meta:
        model = Plan
        fields = (
            "id", "name", "code", "price", "currency", "cycle", "is_visible", "featured",
            "employee_limit", "gate_limit", "storage_gb", "grace_days", "is_available",
            "branch_limit", "monthly_visit_limit", "modules",
        )


class CatalogQuery(StrictInput):
    page = serializers.IntegerField(min_value=1, max_value=100000, default=1)


class PublicationInput(StrictInput):
    is_visible = serializers.BooleanField()
    is_available = serializers.BooleanField()
    featured = serializers.BooleanField()

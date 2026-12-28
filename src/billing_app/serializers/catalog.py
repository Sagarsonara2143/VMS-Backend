"""Public catalog fields and validation."""

from decimal import Decimal

from rest_framework import serializers

from common.serializers import StrictInput

from ..constants import MAX_TRIAL_DAYS
from ..enums import Cycle, Module
from ..models import Plan


class PlanInput(StrictInput):
    code = serializers.RegexField(r"^[a-z0-9][a-z0-9_-]*$", max_length=40)
    name = serializers.CharField(max_length=100)
    price = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0"))
    currency = serializers.RegexField(r"^[A-Z]{3}$")
    cycle = serializers.ChoiceField(choices=Cycle.choices)
    trial_days = serializers.IntegerField(min_value=0, max_value=MAX_TRIAL_DAYS)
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
            "id", "name", "code", "price", "currency", "cycle", "trial_days",
            "branch_limit", "monthly_visit_limit", "modules",
        )


class CatalogQuery(StrictInput):
    page = serializers.IntegerField(min_value=1, max_value=100000, default=1)

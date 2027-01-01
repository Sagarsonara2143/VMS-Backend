"""Explicit identifiers avoid unrestricted relation queries during validation."""

from rest_framework import serializers
from rest_framework.fields import empty

from common.serializers import StrictInput

from src.gate_app.enums import Direction, GateType
from ..enums import BranchType, EmploymentStatus


class MasterSerializer(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    name = serializers.CharField(max_length=150)
    code = serializers.SlugField(max_length=64)
    is_active = serializers.BooleanField(default=True)

    def validate(self, attrs: dict) -> dict:
        if (set(self.initial_data) - set(self.fields)
                or any(self.fields[key].read_only for key in self.initial_data if key in self.fields)
                or not attrs):
            raise serializers.ValidationError("Unsupported or empty update.")
        return attrs


class BranchSerializer(MasterSerializer):
    kind = serializers.ChoiceField(choices=BranchType.choices)
    address = serializers.CharField(max_length=300)


class DepartmentSerializer(MasterSerializer):
    branch_id = serializers.UUIDField()
    branch_name = serializers.CharField(source="branch.name", read_only=True)
    branch_code = serializers.CharField(source="branch.code", read_only=True)


class DesignationSerializer(MasterSerializer):
    grade = serializers.CharField(max_length=50, allow_blank=True, required=False)


class VisitPurposeSerializer(MasterSerializer):
    description = serializers.CharField(max_length=500, allow_blank=True, required=False)


class EmployeeSerializer(DepartmentSerializer):
    department_id = serializers.UUIDField()
    designation_id = serializers.UUIDField()
    email = serializers.EmailField(max_length=254)
    mobile = serializers.CharField(max_length=32)
    is_host = serializers.BooleanField()
    status = serializers.ChoiceField(choices=EmploymentStatus.choices)


class GateSerializer(DepartmentSerializer):
    kind = serializers.ChoiceField(choices=GateType.choices)
    direction = serializers.ChoiceField(choices=Direction.choices)


class BranchAccessSerializer(StrictInput):
    email = serializers.EmailField(max_length=254)
    grant = serializers.BooleanField()


class OptionalFlag(serializers.BooleanField):
    """DRF reads a boolean missing from a query string as False. Treat it as not supplied."""

    default_empty_html = empty


class ListQuery(serializers.Serializer):
    page = serializers.IntegerField(min_value=1, max_value=100000, default=1)
    search = serializers.CharField(max_length=100, allow_blank=True, default="")
    branch_id = serializers.UUIDField(required=False)
    active = OptionalFlag(required=False)

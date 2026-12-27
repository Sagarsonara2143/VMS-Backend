"""Explicit onboarding and provider action contracts."""

from rest_framework import serializers

from ..constants import REGISTRATION_CODE_LENGTH
from ..enums import TenantStatus
from ..models import CompanyApplication
from ..validators import company_timezones
from .tenant import TenantPageSerializer


class ApplicationInput(serializers.ModelSerializer):
    class Meta:
        model = CompanyApplication
        fields = (
            "name", "legal_name", "code", "industry", "address", "city",
            "state", "postcode", "country", "contact_name", "contact_email",
            "contact_phone", "admin_email", "timezone", "date_format",
        )
        validators = []

    def validate_code(self, value: str) -> str:
        return value.lower()

    def validate_timezone(self, value: str) -> str:
        if value not in company_timezones():
            raise serializers.ValidationError("Select a supported company time zone.")
        return value

    def validate_admin_email(self, value: str) -> str:
        return value.lower()

    def to_internal_value(self, data: object) -> dict:
        attrs = super().to_internal_value(data)
        if set(data) - set(self.fields):
            raise serializers.ValidationError({"non_field_errors": ["Unsupported application fields."]})
        return attrs


class ApplicationSummary(serializers.ModelSerializer):
    status = serializers.SerializerMethodField()

    class Meta:
        model = CompanyApplication
        fields = ("id", "name", "code", "status", "created_at")

    def get_status(self, obj: CompanyApplication) -> str:
        return obj.tenant.status if obj.tenant_id else TenantStatus.PENDING


class ApplicationReview(ApplicationSummary):
    plan_valid = serializers.BooleanField(read_only=True)

    class Meta(ApplicationSummary.Meta):
        fields = ApplicationSummary.Meta.fields + ("plan_valid",) + tuple(
            key for key in ApplicationInput.Meta.fields if key not in ("name", "code")
        )


class ApplicationQuery(TenantPageSerializer):
    search = serializers.CharField(max_length=100, required=False, allow_blank=True)


class DecisionInput(serializers.Serializer):
    reason = serializers.CharField(max_length=300)

    def validate(self, attrs: dict) -> dict:
        if set(self.initial_data) != {"reason"}:
            raise serializers.ValidationError("Only the decision reason is accepted.")
        return attrs


class RegistrationVerification(serializers.Serializer):
    application = ApplicationInput()
    verification_code = serializers.RegexField(
        r"^[0-9a-fA-F]+$", min_length=REGISTRATION_CODE_LENGTH, max_length=REGISTRATION_CODE_LENGTH
    )

    def validate(self, attrs: dict) -> dict:
        if set(self.initial_data) != set(self.fields):
            raise serializers.ValidationError("Unsupported verification fields.")
        return attrs

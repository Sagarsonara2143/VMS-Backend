"""Explicit onboarding and provider action contracts."""

from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from rest_framework import serializers

from ..enums import TenantStatus
from ..models import CompanyApplication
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
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise serializers.ValidationError("Enter a valid IANA time zone.") from exc
        return value

    def validate_admin_email(self, value: str) -> str:
        return value.lower()

    def validate(self, attrs: dict) -> dict:
        if set(self.initial_data) - set(self.fields):
            raise serializers.ValidationError("Unsupported application fields.")
        return attrs


class ApplicationSummary(serializers.ModelSerializer):
    status = serializers.SerializerMethodField()

    class Meta:
        model = CompanyApplication
        fields = ("id", "name", "code", "status", "created_at")

    def get_status(self, obj: CompanyApplication) -> str:
        return obj.tenant.status if obj.tenant_id else TenantStatus.PENDING


class ApplicationReview(ApplicationSummary):
    class Meta(ApplicationSummary.Meta):
        fields = ApplicationSummary.Meta.fields + tuple(
            key for key in ApplicationInput.Meta.fields if key not in ("name", "code")
        )


class ApplicationQuery(TenantPageSerializer):
    search = serializers.CharField(max_length=100, required=False, allow_blank=True)


class DecisionInput(serializers.Serializer):
    reason = serializers.CharField(max_length=300)

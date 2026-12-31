"""Explicit onboarding and provider action contracts."""

from rest_framework import serializers

from common.serializers import StrictInput

from ..constants import REGISTRATION_CODE_LENGTH
from ..enums import TenantStatus
from ..models import CompanyApplication
from ..validators import company_timezones
from .tenant import TenantPageSerializer


class CompanyCodeInput(StrictInput):
    code = serializers.SlugField(max_length=64)

    def validate_code(self, value: str) -> str:
        return value.lower()


class ResumeInput(CompanyCodeInput):
    admin_email = serializers.EmailField(max_length=254)

    def validate_admin_email(self, value: str) -> str:
        return value.lower()


class CompanyIdentityInput(ResumeInput):
    name = serializers.CharField(min_length=2, max_length=200)

    def validate_name(self, value: str) -> str:
        if any(ord(character) < 32 for character in value):
            raise serializers.ValidationError("Company name contains unsupported characters.")
        return " ".join(value.split())


class ApplicationInput(CompanyIdentityInput, serializers.ModelSerializer):
    class Meta:
        model = CompanyApplication
        fields = (
            "name", "legal_name", "code", "industry", "address", "city",
            "state", "postcode", "country", "contact_name", "contact_email",
            "contact_phone", "admin_email", "timezone", "date_format",
        )
        validators = []

    def validate_timezone(self, value: str) -> str:
        if value not in company_timezones():
            raise serializers.ValidationError("Select a supported company time zone.")
        return value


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
    sort = serializers.ChoiceField(choices=("recent", "oldest", "name", "name_desc"), required=False)
    status = serializers.ChoiceField(choices=TenantStatus.choices, required=False)
    search = serializers.CharField(max_length=100, required=False, allow_blank=True)


class DecisionInput(StrictInput):
    reason = serializers.CharField(max_length=300)


class VerificationCodeField(serializers.CharField):
    """Preserve leading zeroes and reject JSON numbers and non-ASCII digits."""

    def to_internal_value(self, data: object) -> str:
        if not (isinstance(data, str) and len(data) == REGISTRATION_CODE_LENGTH
                and data.isascii() and data.isdigit()):
            raise serializers.ValidationError(f"Enter the {REGISTRATION_CODE_LENGTH}-digit verification code.")
        return data


class RegistrationVerification(StrictInput):
    application = ApplicationInput()
    verification_code = VerificationCodeField(trim_whitespace=False)

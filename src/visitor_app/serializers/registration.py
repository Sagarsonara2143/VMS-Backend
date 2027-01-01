"""Bounded configuration and registration inputs; tenant and gate scope are server-owned."""

from rest_framework import serializers

from common.serializers import StrictInput
from ..constants import DEFAULT_UPLOAD_LIMITS, MAX_TRANSLATION_LENGTH, MAX_UPLOAD_BYTES, OPTIONAL_FIELDS, TEXT_FIELDS
from ..enums import RegistrationMode


def translations(value):
    if not isinstance(value, dict) or not 1 <= len(value) <= 20:
        raise serializers.ValidationError("Provide translated content.")
    for language, text in value.items():
        if not isinstance(language, str) or not 2 <= len(language) <= 16 or not language.replace("-", "").isalpha():
            raise serializers.ValidationError("Use language codes such as en, hi or gu.")
        if not isinstance(text, str) or not text.strip() or len(text) > MAX_TRANSLATION_LENGTH:
            raise serializers.ValidationError("Provide bounded, nonempty notice text.")
    return value


class NoticeInput(StrictInput):
    version = serializers.IntegerField(min_value=1)
    translations = serializers.JSONField(validators=[translations])
    consent_required = serializers.BooleanField(default=True)
    approved = serializers.BooleanField(default=False)


class PolicyInput(StrictInput):
    branch_id = serializers.UUIDField()
    visitor_type_id = serializers.UUIDField()
    notice_id = serializers.UUIDField()
    version = serializers.IntegerField(min_value=1)
    fields = serializers.DictField(child=serializers.ChoiceField(choices=["optional", "required"]), default=dict)
    upload_limits = serializers.DictField(child=serializers.IntegerField(min_value=1, max_value=MAX_UPLOAD_BYTES),
                                         default=lambda: dict(DEFAULT_UPLOAD_LIMITS))
    host_required = serializers.BooleanField(default=True)
    induction_required = serializers.BooleanField(default=True)
    mobile_otp_required = serializers.BooleanField(default=False)
    approved = serializers.BooleanField(default=False)
    enabled = serializers.BooleanField(default=True)

    def validate_fields(self, value):
        if set(value) - OPTIONAL_FIELDS:
            raise serializers.ValidationError("Unknown visitor field.")
        return value

    def validate_upload_limits(self, value):
        if set(value) - {"photograph", "identity_document", "other_document"}:
            raise serializers.ValidationError("Unknown upload category.")
        return value


class RegistrationInput(StrictInput):
    request_key = serializers.UUIDField()
    policy_id = serializers.UUIDField()
    purpose_id = serializers.UUIDField()
    host_id = serializers.UUIDField(required=False, allow_null=True)
    full_name = serializers.CharField(max_length=150)
    visit_date = serializers.DateField()
    details = serializers.DictField(child=serializers.CharField(max_length=500), default=dict)
    language = serializers.CharField(max_length=16)
    consent = serializers.BooleanField()

    def validate_details(self, value):
        if set(value) - TEXT_FIELDS:
            raise serializers.ValidationError("Unsupported visitor details; documents require private upload.")
        if "email" in value:
            serializers.EmailField().run_validation(value["email"])
        return value


class PublicRegistrationInput(RegistrationInput):
    token = serializers.CharField(max_length=2048, trim_whitespace=False)


class AssistedRegistrationInput(RegistrationInput):
    gate_id = serializers.UUIDField()
    mode = serializers.ChoiceField(choices=[RegistrationMode.ASSISTED, RegistrationMode.PRE_REGISTERED])


class GateFormInput(StrictInput):
    token = serializers.CharField(max_length=2048, trim_whitespace=False)


class ReceiptInput(StrictInput):
    receipt = serializers.CharField(max_length=2048, trim_whitespace=False)


class EnabledInput(StrictInput):
    enabled = serializers.BooleanField()


class HostLookupInput(GateFormInput):
    email = serializers.EmailField(max_length=254)


class UploadInput(GateFormInput):
    request_key = serializers.UUIDField()
    policy_id = serializers.UUIDField()
    category = serializers.ChoiceField(choices=["photograph", "identity_document", "other_document"])
    file = serializers.FileField(max_length=255)
    consent = serializers.BooleanField()
    language = serializers.CharField(max_length=16)

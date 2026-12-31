"""Company invitation input validation."""

from rest_framework import serializers
from ..selectors.applications import code_reserved


class InvitationInput(serializers.Serializer):
    name = serializers.CharField(max_length=200)
    code = serializers.RegexField(r"^[a-z0-9][a-z0-9_-]*$", max_length=64, error_messages={"invalid": "Use lowercase letters, numbers, hyphens or underscores, starting with a letter or number."})
    admin_email = serializers.EmailField(max_length=254)

    def validate_name(self, value):
        value = " ".join(value.split())
        if len(value) < 2:
            raise serializers.ValidationError("Enter a company name with at least 2 characters.")
        if any(ord(character) < 32 for character in value):
            raise serializers.ValidationError("Company name contains unsupported characters.")
        return value

    def validate_code(self, value):
        if code_reserved(value):
            raise serializers.ValidationError("This company code is already registered. Choose a different code.")
        return value

    def validate_admin_email(self, value):
        return value.strip().lower()



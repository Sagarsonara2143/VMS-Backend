"""Company invitation input validation."""

from rest_framework import serializers

from ..selectors.applications import code_reserved
from .application import CompanyIdentityInput


class InvitationInput(CompanyIdentityInput):
    def validate_code(self, value: str) -> str:
        code = super().validate_code(value)
        if code_reserved(code):
            raise serializers.ValidationError("This company code is already registered. Choose a different code.")
        return code

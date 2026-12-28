"""Sign-in request validation. No authentication is performed here."""

from rest_framework import serializers

from common.serializers import StrictInput

from ..models import User


class LoginSerializer(StrictInput):
    """Normalize only the identifier and keep both credentials write-only."""

    email = serializers.EmailField(
        max_length=User._meta.get_field("email").max_length, write_only=True
    )
    enroll = serializers.BooleanField(required=False, write_only=True)
    password = serializers.CharField(max_length=1024, write_only=True, trim_whitespace=False)

    def validate_email(self, value: str) -> str:
        """Match the account manager's email lookup behavior."""
        return User.objects.normalize_email(value)


class RefreshInput(StrictInput):
    refresh = serializers.CharField(
        max_length=4096, required=False, write_only=True, trim_whitespace=False,
    )

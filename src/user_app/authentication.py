"""DRF authentication for revocable access tokens."""

from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.tokens import Token

from .exception import SessionDenied
from .models import User
from .services.session import current_user


class SessionAuthentication(JWTAuthentication):
    """Require both verified JWT claims and an active server session."""

    def get_user(self, validated_token: Token) -> User:
        try:
            return current_user(validated_token)
        except SessionDenied as exc:
            raise AuthenticationFailed() from exc

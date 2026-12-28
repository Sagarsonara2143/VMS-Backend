"""Public, CSRF-protected application submission. No login or membership issued."""

from rest_framework.exceptions import APIException, Throttled, ValidationError
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from src.user_app.views.session import BrowserEndpoint

from ..constants import REGISTRATION_COOLDOWN, REGISTRATION_TTL
from ..exception import (
    ApplicationConflict,
    InvalidRegistrationCode,
    IsolationUnavailableError,
    RegistrationCooldown,
    RegistrationUnavailable,
)
from ..serializers.application import ApplicationInput, RegistrationVerification
from ..services import registration
from ..validators import company_timezones


class PublicRegistrationEndpoint(BrowserEndpoint):
    throttle_classes = [ScopedRateThrottle]

    def handle_exception(self, exc: Exception) -> Response:
        if isinstance(exc, RegistrationCooldown):
            exc = Throttled(wait=exc.wait)
        elif isinstance(exc, InvalidRegistrationCode):
            exc = ValidationError({"verification_code": ["Invalid or expired code."]})
        elif isinstance(exc, (RegistrationUnavailable, IsolationUnavailableError, ApplicationConflict)):
            status = 409 if isinstance(exc, ApplicationConflict) else 503
            exc = APIException()
            exc.status_code = status
        return super().handle_exception(exc)


class RegistrationView(PublicRegistrationEndpoint):
    throttle_scope = "registration_send"

    def post(self, request: Request) -> Response:
        form = ApplicationInput(data=request.data)
        form.is_valid(raise_exception=True)
        registration.request_code(form.validated_data)
        return Response({
            "accepted": True,
            "expires_in": REGISTRATION_TTL,
            "resend_after": REGISTRATION_COOLDOWN,
        }, status=202)


class VerifyRegistrationView(PublicRegistrationEndpoint):
    throttle_scope = "registration_verify"

    def post(self, request: Request) -> Response:
        form = RegistrationVerification(data=request.data)
        form.is_valid(raise_exception=True)
        record = registration.verify(request_id=request.request_id, **form.validated_data)
        return Response({"status": "pending_payment", "payment_token": registration.payment_token(record)}, status=201)


class CompanyTimeZonesView(BrowserEndpoint):
    """Expose only the supported time zone identifiers, without tenant data."""

    def get(self, request: Request) -> Response:
        return Response({"timezones": company_timezones()})

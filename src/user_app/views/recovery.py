"""CSRF-protected password recovery and second-factor endpoints."""

from django.core.exceptions import ValidationError as PasswordError
from rest_framework.exceptions import ValidationError
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from ..exception import InvalidReset
from ..serializers.recovery import (
    ForgotPasswordSerializer,
    ResetPasswordSerializer,
    VerifyFactorSerializer,
)
from ..services import invitations, recovery, session
from .session import BrowserEndpoint, issue_response


class ForgotPasswordView(BrowserEndpoint):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "recovery"

    def post(self, request: Request) -> Response:
        form = ForgotPasswordSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        recovery.request_reset(**form.validated_data)
        return Response({"accepted": True}, status=202)


class ResetPasswordView(BrowserEndpoint):
    operation = staticmethod(recovery.reset_password)
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "recovery"

    def post(self, request: Request) -> Response:
        form = ResetPasswordSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        try:
            self.operation(**form.validated_data)
        except InvalidReset as exc:
            raise ValidationError({"token": ["Invalid or expired link."]}) from exc
        except PasswordError as exc:
            raise ValidationError({"new_password": exc.messages}) from exc
        return Response(status=204)


class AcceptInvitationView(ResetPasswordView):
    operation = staticmethod(invitations.accept)


class VerifyFactorView(BrowserEndpoint):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "factor"

    def post(self, request: Request) -> Response:
        form = VerifyFactorSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        pair, codes = session.verify_factor(**form.validated_data)
        response = issue_response(request, pair)
        if codes:
            response.data["recovery_codes"] = codes
        return response

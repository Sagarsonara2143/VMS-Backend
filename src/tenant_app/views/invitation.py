"""Provider-only onboarding invitation delivery."""

from rest_framework.exceptions import APIException, PermissionDenied, Throttled
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from ..exception import RegistrationCooldown, RegistrationUnavailable
from ..permissions import can_manage_companies
from ..serializers.invitation import InvitationInput
from ..services.invitation import invite_company
from .tenant import DirectoryView


class InvitationView(DirectoryView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "company_invitation"

    def handle_exception(self, exc: Exception) -> Response:
        if isinstance(exc, RegistrationCooldown):
            exc = Throttled(wait=exc.wait)
        elif isinstance(exc, RegistrationUnavailable):
            exc = APIException("Invitation email is unavailable. Please try again later.")
            exc.status_code = 503
        return super().handle_exception(exc)

    def post(self, request: Request) -> Response:
        if not can_manage_companies(request.user):
            raise PermissionDenied()
        form = InvitationInput(data=request.data)
        form.is_valid(raise_exception=True)
        invite_company(actor_id=request.user.pk, request_id=request.request_id, **form.validated_data)
        return Response({"accepted": True}, status=202)

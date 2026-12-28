"""Review subscription status or start one bounded trial."""

from uuid import UUID

from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.request import Request
from rest_framework.response import Response

from src.tenant_app.exception import IsolationUnavailableError, ProviderAccessDenied, TenantAccessDeniedError

from ..exception import BillingUnavailable
from ..serializers.subscription import SubscriptionOutput, TrialInput
from ..services.subscriptions import manage_subscription
from .catalog import BillingEndpoint


class SubscriptionView(BillingEndpoint):
    def handle_exception(self, exc: Exception) -> Response:
        if isinstance(exc, ProviderAccessDenied):
            exc = PermissionDenied()
        elif isinstance(exc, TenantAccessDeniedError):
            exc = NotFound()
        elif isinstance(exc, IsolationUnavailableError):
            exc = BillingUnavailable()
        return super().handle_exception(exc)

    def get(self, request: Request, application_id: UUID) -> Response:
        result, _ = manage_subscription(
            actor=request.user, application_id=application_id, request_id=request.request_id
        )
        return Response(SubscriptionOutput(result).data)

    def post(self, request: Request, application_id: UUID) -> Response:
        form = TrialInput(data=request.data)
        form.is_valid(raise_exception=True)
        result, created = manage_subscription(
            actor=request.user, application_id=application_id, request_id=request.request_id,
            **form.validated_data,
        )
        return Response(SubscriptionOutput(result).data, status=201 if created else 200)

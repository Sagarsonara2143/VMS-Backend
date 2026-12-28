"""Review subscription status or start one bounded trial."""

from uuid import UUID

from rest_framework.request import Request
from rest_framework.response import Response

from ..serializers.subscription import SubscriptionOutput, PlanSelection
from ..services.subscriptions import manage_subscription
from .catalog import BillingEndpoint


class SubscriptionView(BillingEndpoint):
    def get(self, request: Request, application_id: UUID) -> Response:
        result, _ = manage_subscription(
            actor=request.user, application_id=application_id, request_id=request.request_id
        )
        return Response(SubscriptionOutput(result).data)

    def post(self, request: Request, application_id: UUID) -> Response:
        form = PlanSelection(data=request.data)
        form.is_valid(raise_exception=True)
        result, created = manage_subscription(
            actor=request.user, application_id=application_id, request_id=request.request_id,
            **form.validated_data,
        )
        return Response(SubscriptionOutput(result).data, status=201 if created else 200)

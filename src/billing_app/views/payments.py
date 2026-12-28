"""Authenticated checkout and a signed, raw-body Stripe webhook."""

from uuid import UUID

from django.conf import settings
from django.core.cache import cache
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from integrations.payments.stripe_gateway import verified_event

from ..constants import STRIPE_PORTAL_CACHE_KEY, STRIPE_WEBHOOK_LIMIT
from ..exception import InvalidPaymentEvent
from ..serializers.subscription import PlanSelection
from ..services.checkout import checkout
from ..services.webhooks import reconcile
from .catalog import BillingEndpoint


class CheckoutView(BillingEndpoint):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "stripe_checkout"

    def post(self, request: Request, application_id: UUID) -> Response:
        form = PlanSelection(data=request.data)
        form.is_valid(raise_exception=True)
        url = checkout(
            actor=request.user, application_id=application_id, request_id=request.request_id,
            **form.validated_data,
        )
        return Response({"url": url})


class PortalView(BillingEndpoint):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request: Request) -> Response:
        return Response({"url": cache.get(STRIPE_PORTAL_CACHE_KEY) if settings.STRIPE_ENABLED else None})


class StripeWebhookView(BillingEndpoint):
    authentication_classes = []
    permission_classes = [AllowAny]
    parser_classes = []

    def post(self, request: Request) -> Response:
        if not settings.STRIPE_ENABLED or not settings.STRIPE_WEBHOOK_SECRET:
            raise NotFound()
        try:
            if not 0 < int(request.META.get("CONTENT_LENGTH") or 0) <= STRIPE_WEBHOOK_LIMIT:
                raise InvalidPaymentEvent
            event = verified_event(request.body, request.headers.get("Stripe-Signature", ""))
            reconcile(event)
        except (ValueError, InvalidPaymentEvent):
            raise ValidationError("Invalid payment event.") from None
        return Response({})

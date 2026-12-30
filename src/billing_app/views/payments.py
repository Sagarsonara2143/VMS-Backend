"""Authenticated checkout and a signed, raw-body Stripe webhook."""

from uuid import UUID

from django.conf import settings
from django.core.cache import cache
from rest_framework.exceptions import APIException, NotFound, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from integrations.payments.stripe_gateway import verified_event

from ..constants import STRIPE_PORTAL_CACHE_KEY, STRIPE_WEBHOOK_LIMIT
from ..exception import InvalidPaymentEvent
from src.user_app.views.session import BrowserEndpoint
from src.tenant_app.exception import ApplicationConflict, IsolationUnavailableError, TenantAccessDeniedError
from ..exception import BillingConflict, BillingUnavailable
from ..selectors.catalog import offers
from ..serializers.catalog import PlanOutput
from ..serializers.subscription import CustomerSelection, PaymentAccess, PlanSelection
from ..services.checkout import checkout, customer_checkout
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


class CustomerBillingEndpoint(BrowserEndpoint):
    throttle_classes = [ScopedRateThrottle]

    def handle_exception(self, exc: Exception) -> Response:
        if isinstance(exc, TenantAccessDeniedError):
            exc = NotFound()
        elif isinstance(exc, (ApplicationConflict, BillingConflict, IsolationUnavailableError, BillingUnavailable)):
            status = 409 if isinstance(exc, (ApplicationConflict, BillingConflict)) else 503
            exc = APIException()
            exc.status_code = status
        return super().handle_exception(exc)


class OffersView(CustomerBillingEndpoint):
    throttle_scope = "billing_offers"

    def post(self, request: Request) -> Response:
        form = PaymentAccess(data=request.data)
        form.is_valid(raise_exception=True)
        rows, more, reserved = offers(**form.validated_data)
        return Response({"results": PlanOutput(rows, many=True).data, "has_next": more, "reserved_plan_id": reserved})


class CustomerCheckoutView(CustomerBillingEndpoint):
    throttle_scope = "stripe_checkout"

    def post(self, request: Request) -> Response:
        form = CustomerSelection(data=request.data)
        form.is_valid(raise_exception=True)
        url = customer_checkout(request_id=request.request_id, **form.validated_data)
        return Response({"url": url})

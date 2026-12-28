"""Billing endpoints never cache provider responses."""

from uuid import UUID

from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework.exceptions import APIException, NotFound, PermissionDenied
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from src.tenant_app.exception import IsolationUnavailableError, ProviderAccessDenied, TenantAccessDeniedError

from ..exception import BillingConflict, BillingDenied, BillingUnavailable
from ..serializers.catalog import CatalogQuery, PlanInput, PlanOutput, PublicationInput
from ..services import catalog


@method_decorator(never_cache, name="dispatch")
class BillingEndpoint(APIView):
    def handle_exception(self, exc: Exception) -> Response:
        if isinstance(exc, TenantAccessDeniedError):
            exc = NotFound()
        elif isinstance(exc, (ProviderAccessDenied, BillingDenied)):
            exc = PermissionDenied()
        elif isinstance(exc, (BillingUnavailable, BillingConflict, IsolationUnavailableError)):
            status = 409 if isinstance(exc, BillingConflict) else 503
            exc = APIException()
            exc.status_code = status
        return super().handle_exception(exc)


class PlansView(BillingEndpoint):
    def get(self, request: Request) -> Response:
        query = CatalogQuery(data=request.query_params)
        query.is_valid(raise_exception=True)
        page = query.validated_data["page"]
        rows, more = catalog.list_plans(actor=request.user, page=page)
        return Response({"results": PlanOutput(rows, many=True).data, "has_next": more})

    def post(self, request: Request) -> Response:
        form = PlanInput(data=request.data)
        form.is_valid(raise_exception=True)
        plan = catalog.create_plan(
            actor=request.user, fields=form.validated_data, request_id=request.request_id
        )
        return Response(PlanOutput(plan).data, status=201)


class PlanRevisionView(BillingEndpoint):
    def post(self, request: Request, plan_id: UUID) -> Response:
        form = PlanInput(data=request.data)
        form.is_valid(raise_exception=True)
        plan = catalog.create_plan(
            actor=request.user, replaces=plan_id, fields=form.validated_data, request_id=request.request_id
        )
        return Response(PlanOutput(plan).data, status=201)

    def patch(self, request: Request, plan_id: UUID) -> Response:
        form = PublicationInput(data=request.data)
        form.is_valid(raise_exception=True)
        plan = catalog.publish(
            actor=request.user, plan_id=plan_id, fields=form.validated_data, request_id=request.request_id
        )
        return Response(PlanOutput(plan).data)

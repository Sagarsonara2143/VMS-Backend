"""Applicant and provider onboarding endpoints."""

from uuid import UUID

from rest_framework.exceptions import APIException, PermissionDenied
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.utils.urls import replace_query_param

from ..constants import PAGE_SIZE
from ..enums import CompanyAction
from ..exception import ApplicationConflict, ProviderAccessDenied
from ..serializers.application import (
    ApplicationInput,
    ApplicationQuery,
    ApplicationReview,
    ApplicationSummary,
    DecisionInput,
)
from ..services import onboarding
from .tenant import DirectoryView


class ApplicationEndpoint(DirectoryView):
    def handle_exception(self, exc: Exception) -> Response:
        if isinstance(exc, ProviderAccessDenied):
            exc = PermissionDenied()
        elif isinstance(exc, ApplicationConflict):
            exc = APIException()
            exc.status_code = 409
        return super().handle_exception(exc)


class ApplicationsView(ApplicationEndpoint):
    throttle_classes = [ScopedRateThrottle]

    def get_throttles(self):
        self.throttle_scope = "company_submit" if self.request.method == "POST" else None
        return super().get_throttles()

    def get(self, request: Request) -> Response:
        query = ApplicationQuery(data=request.query_params)
        query.is_valid(raise_exception=True)
        provider, count, rows, totals = onboarding.list_applications(
            actor=request.user, request_id=request.request_id, **query.validated_data
        )
        page = query.validated_data["page"]
        url = replace_query_param(request.path, "search", query.validated_data.get("search", ""))
        if "status" in query.validated_data:
            url = replace_query_param(url, "status", query.validated_data["status"])
        serializer = ApplicationReview if provider else ApplicationSummary
        return Response({
            "can_manage": provider,
            **({"totals": totals} if provider else {}),
            "count": count,
            "next": replace_query_param(url, "page", page + 1) if page * PAGE_SIZE < count else None,
            "previous": replace_query_param(url, "page", page - 1) if page > 1 else None,
            "results": serializer(rows, many=True).data,
        })

    def post(self, request: Request) -> Response:
        form = ApplicationInput(data=request.data)
        form.is_valid(raise_exception=True)
        application = onboarding.submit(
            actor=request.user, fields=form.validated_data, request_id=request.request_id
        )
        return Response(ApplicationSummary(application).data, status=201)


class DecisionView(ApplicationEndpoint):
    def post(self, request: Request, application_id: UUID, action: CompanyAction) -> Response:
        form = DecisionInput(data=request.data)
        form.is_valid(raise_exception=True)
        application = onboarding.decide(
            actor=request.user, application_id=application_id, action=action,
            request_id=request.request_id, **form.validated_data,
        )
        return Response(ApplicationSummary(application).data)

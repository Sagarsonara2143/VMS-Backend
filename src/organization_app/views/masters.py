"""Authenticated organization master routes."""

from uuid import UUID

from rest_framework.exceptions import APIException, MethodNotAllowed
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.utils.urls import replace_query_param
from rest_framework.throttling import ScopedRateThrottle

from src.role_app.views.access import RoleEndpoint
from src.gate_app.models import Gate
from common.responses import failure
from ..exception import MasterConflict, MasterLimitReached, MasterPlanRequired
from ..serializers.dashboard import DashboardSerializer
from ..serializers.masters import BranchAccessSerializer, ListQuery
from ..serializers.employee_import import EmployeeImportSerializer
from ..services import masters
from ..models import Branch, Employee


class MasterEndpoint(RoleEndpoint):
    def handle_exception(self, exc: Exception) -> Response:
        if isinstance(exc, MasterConflict):
            message = "Check for duplicate codes (including inactive records), changed references or active dependent records."
            if isinstance(exc, MasterPlanRequired):
                message = "No valid paid plan is available for this record. Check the company's subscription."
            elif isinstance(exc, MasterLimitReached):
                message = (
                    "The plan limit for active records of this type has been reached. "
                    "Review your plan or deactivate an unused record."
                )
            conflict = APIException()
            conflict.status_code = 409
            response = super().handle_exception(conflict)
            response.data = failure(409, getattr(self.request, "request_id", None),
                                    errors={"non_field_errors": [message]})
            return response
        return super().handle_exception(exc)


class MasterView(MasterEndpoint):
    model = None
    serializer = None

    def get(self, request: Request, tenant_id: UUID, pk: UUID | None = None) -> Response:
        form = ListQuery(data=request.query_params)
        form.is_valid(raise_exception=True)
        result = masters.read(self.actor(request), self.model, form.validated_data, pk, include_capacity=True)
        if pk:
            return Response(self.serializer(result).data)
        count, rows, record_capacity = result
        page = form.validated_data["page"]
        url = request.get_full_path()
        return Response({
            "count": count, "results": self.serializer(rows, many=True).data,
            "branch_capacity": record_capacity if self.model is Branch else None,
            "employee_capacity": record_capacity if self.model is Employee else None,
            "gate_capacity": record_capacity if self.model is Gate else None,
            "next": replace_query_param(url, "page", page + 1) if page * masters.PAGE_SIZE < count else None,
            "previous": replace_query_param(url, "page", page - 1) if page > 1 else None,
        })

    def _save(self, request: Request, pk: UUID | None) -> Response:
        form = self.serializer(data=request.data, partial=pk is not None)
        form.is_valid(raise_exception=True)
        row = masters.save_master(self.actor(request), self.model, form.validated_data, pk)
        return Response(self.serializer(row).data, status=200 if pk else 201)

    def post(self, request: Request, tenant_id: UUID, pk: UUID | None = None) -> Response:
        if pk:
            raise MethodNotAllowed("POST")
        return self._save(request, None)

    def patch(self, request: Request, tenant_id: UUID, pk: UUID | None = None) -> Response:
        if not pk:
            raise MethodNotAllowed("PATCH")
        return self._save(request, pk)

    def delete(self, request: Request, tenant_id: UUID, pk: UUID | None = None) -> Response:
        if not pk:
            raise MethodNotAllowed("DELETE")
        masters.save_master(self.actor(request), self.model, {"is_active": False}, pk)
        return Response({})


class BranchAccessView(MasterEndpoint):
    def post(self, request: Request, tenant_id: UUID, pk: UUID) -> Response:
        form = BranchAccessSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        masters.branch_access(self.actor(request), pk, **form.validated_data)
        return Response({})


class DashboardView(MasterEndpoint):
    def get(self, request: Request, tenant_id: UUID) -> Response:
        return Response(DashboardSerializer(masters.dashboard(self.actor(request))).data)


class EmployeeImportView(MasterEndpoint):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "employee_import"

    def post(self, request: Request, tenant_id: UUID) -> Response:
        form = EmployeeImportSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        return Response(masters.import_employees(self.actor(request), form.validated_data["csv"]))

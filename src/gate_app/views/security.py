"""HTTP adapters for gate assignments and registration references."""

from rest_framework.exceptions import APIException, NotFound
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.utils.urls import replace_query_param

from src.organization_app.views.masters import MasterEndpoint
from src.tenant_app.exception import IsolationUnavailableError
from src.tenant_app.serializers.tenant import TenantPageSerializer
from src.user_app.views.session import BrowserEndpoint

from ..constants import GATE_PAGE_SIZE
from ..exception import GateReferenceUnavailable
from ..serializers.security import AssignedGateSerializer, EmptyInput, GuardChange, GuardSerializer, ResolveRegistration
from ..services import security


def _page(request, page, count, rows, serializer):
    url = request.get_full_path()
    return Response({
        "count": count, "results": serializer(rows, many=True).data,
        "next": replace_query_param(url, "page", page + 1) if count > page * GATE_PAGE_SIZE else None,
        "previous": replace_query_param(url, "page", page - 1) if page > 1 else None,
    })


def _number(request):
    query = TenantPageSerializer(data=request.query_params)
    query.is_valid(raise_exception=True)
    return query.validated_data["page"]


class GateGuardsView(MasterEndpoint):
    def get(self, request, tenant_id, gate_id):
        page = _number(request)
        count, rows = security.guards(self.actor(request), gate_id, page)
        return _page(request, page, count, rows, GuardSerializer)

    def post(self, request, tenant_id, gate_id):
        form = GuardChange(data=request.data)
        form.is_valid(raise_exception=True)
        security.change_guard(self.actor(request), gate_id, **form.validated_data)
        return Response({})


class AssignedGatesView(MasterEndpoint):
    def get(self, request, tenant_id):
        page = _number(request)
        count, rows = security.assigned_gates(self.actor(request), page)
        return _page(request, page, count, rows, AssignedGateSerializer)


class GateRegistrationView(MasterEndpoint):
    def get(self, request, tenant_id, gate_id):
        return Response(security.registration_state(self.actor(request), gate_id))

    def post(self, request, tenant_id, gate_id):
        form = EmptyInput(data=request.data)
        form.is_valid(raise_exception=True)
        return Response(security.rotate_registration(self.actor(request), gate_id))


class DisableGateRegistrationView(MasterEndpoint):
    def post(self, request, tenant_id, gate_id):
        form = EmptyInput(data=request.data)
        form.is_valid(raise_exception=True)
        security.disable_registration(self.actor(request), gate_id)
        return Response({})


class ResolveGateRegistrationView(BrowserEndpoint):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "gate_registration"

    def post(self, request):
        form = ResolveRegistration(data=request.data)
        form.is_valid(raise_exception=True)
        return Response(security.resolve_registration(form.validated_data["token"]))

    def handle_exception(self, exc):
        if isinstance(exc, GateReferenceUnavailable):
            exc = NotFound()
        elif isinstance(exc, IsolationUnavailableError):
            exc = APIException()
            exc.status_code = 503
        return super().handle_exception(exc)

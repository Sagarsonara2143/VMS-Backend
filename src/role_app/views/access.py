"""Role APIs derive actor identity exclusively from authenticated requests."""

from uuid import UUID

from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework.exceptions import APIException, NotFound, PermissionDenied
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.utils.urls import replace_query_param
from rest_framework.views import APIView

from src.tenant_app.exception import IsolationUnavailableError, TenantAccessDeniedError
from src.tenant_app.serializers.tenant import TenantPageSerializer

from ..constants import ROLE_PAGE_SIZE
from ..exception import RoleAccessDenied, RoleConflict, RoleTargetUnavailable
from ..serializers.access import AssignmentSerializer, CreateRoleSerializer, RoleSerializer
from ..services import access


@method_decorator(never_cache, name="dispatch")
class RoleEndpoint(APIView):
    def handle_exception(self, exc: Exception) -> Response:
        if isinstance(exc, (RoleTargetUnavailable, TenantAccessDeniedError)):
            exc = NotFound()
        elif isinstance(exc, RoleAccessDenied):
            exc = PermissionDenied()
        elif isinstance(exc, (IsolationUnavailableError, RoleConflict)):
            status = 409 if isinstance(exc, RoleConflict) else 503
            exc = APIException()
            exc.status_code = status
        return super().handle_exception(exc)

    def actor(self, request: Request) -> access.Actor:
        return access.Actor(request.user.pk, self.kwargs["tenant_id"], request.request_id)


class PermissionsView(RoleEndpoint):
    def get(self, request: Request, tenant_id: UUID) -> Response:
        granted = access.effective_permissions(self.actor(request))
        return Response({"tenant_id": tenant_id, "permissions": granted})


class RolesView(RoleEndpoint):
    def get(self, request: Request, tenant_id: UUID) -> Response:
        params = TenantPageSerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        page = params.validated_data["page"]
        count, rows = access.list_roles(
            self.actor(request), offset=(page - 1) * ROLE_PAGE_SIZE, limit=ROLE_PAGE_SIZE
        )
        return Response({
            "count": count,
            "results": RoleSerializer(rows, many=True).data,
            "next": replace_query_param(request.path, "page", page + 1) if count > page * ROLE_PAGE_SIZE else None,
            "previous": replace_query_param(request.path, "page", page - 1) if page > 1 else None,
        })

    def post(self, request: Request, tenant_id: UUID) -> Response:
        form = CreateRoleSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        role = access.create_role(self.actor(request), **form.validated_data)
        return Response(RoleSerializer(role).data, status=201)


class AssignmentView(RoleEndpoint):
    def post(self, request: Request, tenant_id: UUID, role_id: UUID, revoke: bool) -> Response:
        form = AssignmentSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        access.change_assignment(
            self.actor(request), role_id=role_id, revoke=revoke, **form.validated_data
        )
        return Response(status=204)

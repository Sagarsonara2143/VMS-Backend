"""Read-only tenant selection. No client-provided user or role is trusted."""

from uuid import UUID

from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework.exceptions import APIException, NotFound
from rest_framework.response import Response
from rest_framework.request import Request
from rest_framework.utils.urls import replace_query_param
from rest_framework.views import APIView

from ..constants import PAGE_SIZE
from ..exception import IsolationUnavailableError, TenantAccessDeniedError
from ..serializers.tenant import TenantPageSerializer, TenantSerializer
from ..services.context import list_tenants, tenant_context


@method_decorator(never_cache, name="dispatch")
class DirectoryView(APIView):
    def handle_exception(self, exc: Exception) -> Response:
        if isinstance(exc, TenantAccessDeniedError):
            exc = NotFound()
        elif isinstance(exc, IsolationUnavailableError):
            exc = APIException()
            exc.status_code = 503
        return super().handle_exception(exc)


class TenantListView(DirectoryView):
    def get(self, request: Request) -> Response:
        params = TenantPageSerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        page = params.validated_data["page"]
        count, tenants = list_tenants(
            actor_id=request.user.pk, offset=(page - 1) * PAGE_SIZE, limit=PAGE_SIZE
        )
        url = request.path
        return Response({
            "count": count,
            "next": replace_query_param(url, "page", page + 1) if page * PAGE_SIZE < count else None,
            "previous": replace_query_param(url, "page", page - 1) if page > 1 else None,
            "results": TenantSerializer(tenants, many=True).data,
        })


class TenantContextView(DirectoryView):
    def get(self, request: Request, tenant_id: UUID) -> Response:
        with tenant_context(actor_id=request.user.pk, tenant_id=tenant_id) as tenant:
            return Response(TenantSerializer(tenant).data)

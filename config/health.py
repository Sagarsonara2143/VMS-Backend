"""Public, uncached probes with no tenant or schema dependencies."""

from django.db import DatabaseError, connection
from django.views.decorators.cache import never_cache
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.exceptions import APIException
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response


class DatabaseUnavailable(APIException):
    """The application cannot currently reach its database."""

    status_code = 503


@never_cache
@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def live(request: Request) -> Response:
    """Confirm that Django can serve a request without querying PostgreSQL."""
    return Response({"status": "ok"})


@never_cache
@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def ready(request: Request) -> Response:
    """Verify a database round trip without accessing application tables."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            result = cursor.fetchone()
    except DatabaseError as exc:
        raise DatabaseUnavailable() from exc
    if result != (1,):
        raise DatabaseUnavailable()
    return Response({"status": "ok"})

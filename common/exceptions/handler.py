"""Normalize DRF errors while preserving status and protocol headers."""

import logging
from http import HTTPStatus

from django.http import HttpRequest, JsonResponse
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger(__name__)


def api_exception_handler(exc: Exception, context: dict) -> Response | None:
    """Keep unexpected failures on Django's exception and rollback path."""
    response = exception_handler(exc, context)
    if response is None:
        return None

    status = HTTPStatus(response.status_code)
    request_id = context["request"].request_id
    validation = isinstance(exc, ValidationError)
    if status >= 500:
        logger.error("API failure status=%s request_id=%s", status.value, request_id)
    response.data = {
        "code": "validation_error" if validation else status.name.lower(),
        "message": "Request validation failed." if validation else status.phrase,
        "errors": response.data if validation else {},
        "request_id": request_id,
    }
    return response


def server_error(request: HttpRequest) -> JsonResponse:
    """Return a generic JSON response for unhandled errors with DEBUG off."""
    return JsonResponse(
        {
            "code": "internal_server_error",
            "message": "Internal Server Error",
            "errors": {},
            "request_id": getattr(request, "request_id", None),
        },
        status=500,
    )

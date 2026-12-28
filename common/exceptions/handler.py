"""Normalize DRF and Django errors while preserving protocol headers."""

import logging

from django.http import HttpRequest, JsonResponse
from rest_framework.exceptions import ParseError, ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler

from common.responses import failure

logger = logging.getLogger(__name__)


def api_exception_handler(exc: Exception, context: dict) -> Response | None:
    """Keep unexpected failures on Django's exception and rollback path."""
    response = exception_handler(exc, context)
    if response is None:
        return None
    status = response.status_code
    request_id = getattr(context["request"], "request_id", None)
    if status >= 500:
        logger.error("API failure status=%s request_id=%s", status, request_id)
    details = {}
    if isinstance(exc, ValidationError):
        errors = response.data
        details = {
            "code": "validation_error",
            "message": "Request validation failed.",
            "errors": errors if isinstance(errors, dict) else {"non_field_errors": errors},
        }
    elif isinstance(exc, ParseError):
        details = {"code": "invalid_json", "message": "Invalid JSON request."}
    response.data = failure(status, request_id, **details)
    return response


def _error(request: HttpRequest, status: int) -> JsonResponse:
    return JsonResponse(failure(status, getattr(request, "request_id", None)), status=status)


def bad_request(request: HttpRequest, exception: Exception) -> JsonResponse:
    return _error(request, 400)


def forbidden(request: HttpRequest, exception: Exception) -> JsonResponse:
    return _error(request, 403)


def csrf_failure(request: HttpRequest, reason: str = "") -> JsonResponse:
    return _error(request, 403)


def not_found(request: HttpRequest, exception: Exception) -> JsonResponse:
    return _error(request, 404)


def server_error(request: HttpRequest) -> JsonResponse:
    return _error(request, 500)

"""Assign a server-generated reference to each HTTP request."""

from collections.abc import Callable
from uuid import uuid4

from django.http import HttpRequest, HttpResponse


def request_id(get_response: Callable[[HttpRequest], HttpResponse]) -> Callable:
    """Return the same identifier in error bodies and response headers."""
    def middleware(request: HttpRequest) -> HttpResponse:
        request.request_id = uuid4().hex
        response = get_response(request)
        response["X-Request-ID"] = request.request_id
        return response

    return middleware

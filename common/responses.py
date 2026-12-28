"""One public JSON contract for DRF endpoints and Django error handlers."""

from http import HTTPStatus

from rest_framework.renderers import JSONRenderer


def failure(status: int, request_id: str | None, *, errors: object = None,
            code: str | None = None, message: str | None = None) -> dict:
    """Only expose safe, deliberately selected error details."""
    reason = HTTPStatus(status)
    return {
        "success": False,
        "message": message or reason.phrase,
        "data": {
            "code": code or reason.name.lower(),
            "errors": errors or {},
            "request_id": request_id,
        },
    }


class ApiJSONRenderer(JSONRenderer):
    """Keep business payloads intact until the HTTP rendering boundary."""

    def render(self, data, accepted_media_type=None, renderer_context=None) -> bytes:
        context = renderer_context or {}
        response = context.get("response")
        if response is not None and 200 <= response.status_code < 300:
            data = {
                "success": True,
                "message": "Operation completed successfully.",
                "data": data if data is not None else {},
            }
        return super().render(data, accepted_media_type, renderer_context)

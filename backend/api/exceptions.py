"""Custom DRF exception handler returning consistent {"error": "..."} JSON."""

from typing import Any

from rest_framework.response import Response
from rest_framework.views import exception_handler


def _flatten_error(detail: Any) -> str:
    if isinstance(detail, str):
        return detail
    if isinstance(detail, list) and detail:
        return _flatten_error(detail[0])
    if isinstance(detail, dict):
        for val in detail.values():
            msg = _flatten_error(val)
            if msg:
                return msg
    return "Invalid request."


def custom_exception_handler(
    exc: Exception, context: dict[str, Any]
) -> Response | None:
    """Wrap DRF validation/throttle errors into {"error": "..."}."""
    response = exception_handler(exc, context)
    if (
        response is not None
        and isinstance(response.data, (dict, list))
        and "error" not in response.data
    ):
        response.data = {"error": _flatten_error(response.data)}
    return response

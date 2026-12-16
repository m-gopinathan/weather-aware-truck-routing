"""API views (thin HTTP layer only; no business logic)."""

from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response


@api_view(["GET"])
def health(request: Request) -> Response:
    """Return service health status."""
    return Response({"status": "ok"})

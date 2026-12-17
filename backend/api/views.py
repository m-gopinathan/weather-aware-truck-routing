"""API views (thin HTTP layer only; no business logic)."""

from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from api.serializers import TripRequestSerializer
from clients.geocode.base import GeocodeError
from clients.geocode.base import geocode as geocode_places
from clients.openmeteo import WeatherError
from clients.routing.base import RoutingError
from services.analysis import analyze_trip
from services.heatmap import build_heatmap


@api_view(["GET"])
def health(request: Request) -> Response:
    """Return service health status."""
    return Response({"status": "ok"})


@api_view(["GET"])
def geocode(request: Request) -> Response:
    """Geocode a place query string via configured adapter (min 3 chars)."""
    query = (request.query_params.get("q") or "").strip()
    if not query:
        return Response(
            {"error": "Query parameter 'q' is required."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    try:
        results = geocode_places(query)
    except GeocodeError as exc:
        code = (
            status.HTTP_504_GATEWAY_TIMEOUT
            if exc.is_timeout
            else status.HTTP_502_BAD_GATEWAY
        )
        return Response({"error": str(exc)}, status=code)
    return Response(results)


@api_view(["POST"])
def analyze(request: Request) -> Response:
    """Analyze up to 3 routes for weather risk and recommend the safest option."""
    serializer = TripRequestSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    try:
        result = analyze_trip(
            origin=data["origin"],
            destination=data["destination"],
            departure=data["departure"],
            load_lb=data["load_lb"],
            interval=data["interval"],
        )
    except (RoutingError, WeatherError) as exc:
        code = (
            status.HTTP_504_GATEWAY_TIMEOUT
            if exc.is_timeout
            else status.HTTP_502_BAD_GATEWAY
        )
        return Response({"error": str(exc)}, status=code)
    return Response(result)


@api_view(["POST"])
def heatmap(request: Request) -> Response:
    """Return 48-hour precomputed corridor weather risk GeoJSON."""
    serializer = TripRequestSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    try:
        result = build_heatmap(
            origin=data["origin"],
            destination=data["destination"],
            departure=data["departure"],
            load_lb=data["load_lb"],
        )
    except (RoutingError, WeatherError) as exc:
        code = (
            status.HTTP_504_GATEWAY_TIMEOUT
            if exc.is_timeout
            else status.HTTP_502_BAD_GATEWAY
        )
        return Response({"error": str(exc)}, status=code)
    return Response(result)

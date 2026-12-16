"""API views (thin HTTP layer only; no business logic)."""

import requests
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from api.serializers import TripRequestSerializer
from clients.mapbox import geocode as mapbox_geocode
from services.analysis import analyze_trip
from services.heatmap import build_heatmap


@api_view(["GET"])
def health(request: Request) -> Response:
    """Return service health status."""
    return Response({"status": "ok"})


@api_view(["GET"])
def geocode(request: Request) -> Response:
    """Geocode a place query string via Mapbox (or mock fixtures)."""
    query = (request.query_params.get("q") or "").strip()
    if not query:
        return Response(
            {"error": "Query parameter 'q' is required."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    try:
        results = mapbox_geocode(query)
    except requests.RequestException as exc:
        return Response(
            {"error": f"Geocoding service unavailable: {exc}"},
            status=status.HTTP_502_BAD_GATEWAY,
        )
    return Response(results)


@api_view(["POST"])
def analyze(request: Request) -> Response:
    """Analyze 3 candidate routes for weather risk and recommend the safest option."""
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
    except requests.RequestException as exc:
        return Response(
            {"error": f"Upstream routing or weather service error: {exc}"},
            status=status.HTTP_502_BAD_GATEWAY,
        )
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
    except requests.RequestException as exc:
        return Response(
            {"error": f"Upstream routing or weather service error: {exc}"},
            status=status.HTTP_502_BAD_GATEWAY,
        )
    return Response(result)

"""DRF serializers for API request validation."""

from datetime import UTC, datetime, timedelta
from typing import Any

from rest_framework import serializers

from core.geometry import haversine_mi

ALLOWED_INTERVALS = ("auto", "10", "25", "50")
MAX_FORECAST_DAYS = 14
DEPARTURE_GRACE_MINUTES = 5
MIN_TRIP_DISTANCE_MI = 1.0


class PointSerializer(serializers.Serializer):
    """Validated geographic coordinate with a place label."""

    lat = serializers.FloatField(min_value=-90.0, max_value=90.0)
    lng = serializers.FloatField(min_value=-180.0, max_value=180.0)
    label = serializers.CharField(max_length=255, allow_blank=False)


class TripRequestSerializer(serializers.Serializer):
    """Validated request body for /api/analyze/ and /api/heatmap/."""

    origin = PointSerializer()
    destination = PointSerializer()
    departure = serializers.DateTimeField(default_timezone=UTC)
    load_lb = serializers.IntegerField(min_value=1, max_value=80_000)
    interval = serializers.ChoiceField(choices=ALLOWED_INTERVALS, default="auto")

    def validate_departure(self, value: datetime) -> datetime:
        """Ensure departure is between now and +14 days (Open-Meteo forecast range)."""
        dep = value.astimezone(UTC)
        now = datetime.now(UTC)
        earliest = now - timedelta(minutes=DEPARTURE_GRACE_MINUTES)
        latest = now + timedelta(days=MAX_FORECAST_DAYS)
        if dep < earliest or dep > latest:
            raise serializers.ValidationError(
                "Departure must be between now and +14 days (forecast range)."
            )
        return dep

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        """Reject identical or near-identical origin and destination (< 1 mile)."""
        origin = attrs["origin"]
        dest = attrs["destination"]
        dist = haversine_mi(origin["lng"], origin["lat"], dest["lng"], dest["lat"])
        if dist < MIN_TRIP_DISTANCE_MI:
            raise serializers.ValidationError(
                "Origin and destination cannot be identical (must be at least 1 mile apart)."
            )
        return attrs

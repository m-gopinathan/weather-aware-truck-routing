"""OpenRouteService (driving-hgv) routing adapter."""

import logging
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

import requests
from django.conf import settings
from django.core.cache import cache

from clients.routing.base import RawRoute, RoutingError, summarize_steps

logger = logging.getLogger(__name__)

ORS_DIRECTIONS_URL = (
    "https://api.heigit.org/openrouteservice/v2/directions/driving-hgv/geojson"
)
REQUEST_TIMEOUT_S = 12


def _increment_ors_counter() -> None:
    """Track daily ORS calls and warn at 80% of ORS_DAILY_LIMIT."""
    today = datetime.now(UTC).date().isoformat()
    key = f"ors:daily:{today}"
    count = cache.get(key, 0) + 1
    cache.set(key, count, timeout=24 * 3600)
    limit = max(1, settings.ORS_DAILY_LIMIT)
    if count >= int(0.8 * limit):
        logger.warning(
            "ORS daily call count %d has reached >=80%% of limit (%d)", count, limit
        )


def parse_ors_response(data: dict[str, Any]) -> list[RawRoute]:
    """Parse an ORS GeoJSON FeatureCollection into RawRoute objects."""
    routes: list[RawRoute] = []
    for feat in data.get("features", []):
        coords = feat.get("geometry", {}).get("coordinates", [])
        props = feat.get("properties", {})
        summary_obj = props.get("summary", {})
        segments = props.get("segments", [])

        anchors: list[tuple[int, int, float, float]] = []
        all_steps: list[dict[str, Any]] = []
        for seg in segments:
            for step in seg.get("steps", []):
                all_steps.append(step)
                wp = step.get("way_points", [])
                if len(wp) >= 2:
                    anchors.append(
                        (
                            int(wp[0]),
                            int(wp[1]),
                            float(step.get("distance", 0.0)),
                            float(step.get("duration", 0.0)),
                        )
                    )

        routes.append(
            RawRoute(
                coords=[[float(c[0]), float(c[1])] for c in coords],
                distance_m=float(summary_obj.get("distance", 0.0)),
                duration_s=float(summary_obj.get("duration", 0.0)),
                summary=summarize_steps(all_steps),
                truck_factor=1.0,
                anchors=anchors,
            )
        )
    return routes


class ORSRoutingAdapter:
    """OpenRouteService driving-hgv client."""

    def directions(
        self,
        waypoints: Sequence[tuple[float, float]],
        *,
        via_radiuses: Sequence[int] | None = None,
        alternatives: bool = False,
    ) -> list[RawRoute]:
        """Request driving-hgv directions from ORS."""
        if not settings.ORS_API_KEY:
            raise RoutingError("ORS_API_KEY is not configured")

        body: dict[str, Any] = {
            "coordinates": [[float(lng), float(lat)] for lng, lat in waypoints],
            "instructions": True,
        }
        if via_radiuses is not None:
            body["radiuses"] = list(via_radiuses)

        restrictions: dict[str, float] = {}
        if settings.ORS_TRUCK_WEIGHT_T:
            restrictions["weight"] = float(settings.ORS_TRUCK_WEIGHT_T)
        if settings.ORS_TRUCK_HEIGHT_M:
            restrictions["height"] = float(settings.ORS_TRUCK_HEIGHT_M)
        if restrictions:
            body["options"] = {"profile_params": {"restrictions": restrictions}}

        _increment_ors_counter()
        try:
            resp = requests.post(
                ORS_DIRECTIONS_URL,
                json=body,
                headers={
                    "Authorization": settings.ORS_API_KEY,
                    "Content-Type": "application/json",
                },
                timeout=REQUEST_TIMEOUT_S,
            )
        except requests.Timeout as exc:
            raise RoutingError(
                f"ORS request timed out: {exc}", is_timeout=True
            ) from exc
        except requests.RequestException as exc:
            raise RoutingError(f"ORS request failed: {exc}") from exc

        if resp.status_code == 429:
            raise RoutingError("ORS rate limit exceeded (429)", is_rate_limit=True)
        if not resp.ok:
            raise RoutingError(f"ORS HTTP {resp.status_code}: {resp.text[:200]}")

        return parse_ors_response(resp.json())

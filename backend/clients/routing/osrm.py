"""OSRM routing adapter (development & fallback)."""

from collections.abc import Sequence
from typing import Any

import requests
from django.conf import settings

from clients.routing.base import RawRoute, RoutingError, summarize_steps
from core.geometry import TRUCK_FACTOR

REQUEST_TIMEOUT_S = 12


def parse_osrm_response(data: dict[str, Any]) -> list[RawRoute]:
    """Parse an OSRM /route/v1/driving JSON response into RawRoute objects."""
    routes: list[RawRoute] = []
    for route in data.get("routes", []):
        coords = route.get("geometry", {}).get("coordinates", [])
        distances_m: list[float] = []
        durations_s: list[float] = []
        all_steps: list[dict[str, Any]] = []
        for leg in route.get("legs", []):
            all_steps.extend(leg.get("steps", []))
            ann = leg.get("annotation", {})
            distances_m.extend(float(d) for d in ann.get("distance", []))
            durations_s.extend(float(t) for t in ann.get("duration", []))

        routes.append(
            RawRoute(
                coords=[[float(c[0]), float(c[1])] for c in coords],
                distance_m=float(route.get("distance", 0.0)),
                duration_s=float(route.get("duration", 0.0)),
                summary=summarize_steps(all_steps),
                truck_factor=TRUCK_FACTOR,
                distances_m=distances_m,
                durations_s=durations_s,
            )
        )
    return routes


class OSRMRoutingAdapter:
    """OSRM driving client (car profile scaled by TRUCK_FACTOR=1.12)."""

    def directions(
        self,
        waypoints: Sequence[tuple[float, float]],
        *,
        via_radiuses: Sequence[int] | None = None,
        alternatives: bool = False,
    ) -> list[RawRoute]:
        """Request driving routes from OSRM."""
        coord_str = ";".join(f"{lng:.6f},{lat:.6f}" for lng, lat in waypoints)
        url = f"{settings.OSRM_URL}/route/v1/driving/{coord_str}"
        params = {
            "alternatives": "3" if alternatives else "false",
            "overview": "full",
            "geometries": "geojson",
            "steps": "true",
            "annotations": "distance,duration",
        }
        try:
            resp = requests.get(url, params=params, timeout=REQUEST_TIMEOUT_S)
        except requests.Timeout as exc:
            raise RoutingError(
                f"OSRM request timed out: {exc}", is_timeout=True
            ) from exc
        except requests.RequestException as exc:
            raise RoutingError(f"OSRM request failed: {exc}") from exc

        if resp.status_code == 429:
            raise RoutingError("OSRM rate limit exceeded (429)", is_rate_limit=True)
        if not resp.ok:
            raise RoutingError(f"OSRM HTTP {resp.status_code}: {resp.text[:200]}")

        return parse_osrm_response(resp.json())

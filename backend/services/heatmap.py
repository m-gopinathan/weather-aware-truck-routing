"""48-hour corridor weather risk heatmap service."""

from datetime import UTC, datetime, timedelta
from typing import Any

from clients.mapbox import directions, ensure_three
from clients.openmeteo import fetch_weather
from core.geometry import bearing, checkpoint_miles, locate, offset_point
from core.risk import assess
from services.analysis import _build_profile, _iso_utc

GRID_STEP_MI = 25
CORRIDOR_OFFSET_MI = 15.0
HOURS_COUNT = 49  # 0..48 inclusive


def build_heatmap(
    origin: dict[str, Any],
    destination: dict[str, Any],
    departure: datetime,
    load_lb: int,
) -> dict[str, Any]:
    """Precompute 49 hourly risk levels (h0..h48) across the trip corridor."""
    dep_utc = departure.astimezone(UTC)
    t0 = dep_utc.replace(minute=0, second=0, microsecond=0)

    orig_xy = (float(origin["lng"]), float(origin["lat"]))
    dest_xy = (float(destination["lng"]), float(destination["lat"]))
    fallback_brng = bearing(orig_xy[0], orig_xy[1], dest_xy[0], dest_xy[1])

    raw_routes = directions([orig_xy, dest_xy], alternatives=True)
    routes, _ = ensure_three(orig_xy, dest_xy, raw_routes)

    seen: set[tuple[float, float]] = set()
    grid_points: list[tuple[float, float]] = []

    def _add_point(lat: float, lng: float) -> None:
        key = (round(lat, 1), round(lng, 1))
        if key not in seen:
            seen.add(key)
            grid_points.append(key)

    for raw_route in routes:
        profile = _build_profile(raw_route)
        step = max(GRID_STEP_MI, int(profile.total_mi // 25))
        for mile in checkpoint_miles(profile.total_mi, step):
            lng, lat, _ = locate(profile, mile)
            lng_prev, lat_prev, _ = locate(profile, max(0.0, mile - 1.0))
            lng_next, lat_next, _ = locate(profile, min(profile.total_mi, mile + 1.0))
            if (lng_prev, lat_prev) != (lng_next, lat_next):
                local_brng = bearing(lng_prev, lat_prev, lng_next, lat_next)
            else:
                local_brng = fallback_brng

            _add_point(lat, lng)
            for turn in (90.0, -90.0):
                off_lng, off_lat = offset_point(
                    lng, lat, (local_brng + turn) % 360.0, CORRIDOR_OFFSET_MI
                )
                _add_point(off_lat, off_lng)

    if not grid_points:
        return {
            "start": _iso_utc(t0),
            "hours": HOURS_COUNT,
            "geojson": {"type": "FeatureCollection", "features": []},
        }

    start_date = t0.date().isoformat()
    end_date = (t0 + timedelta(hours=HOURS_COUNT - 1)).date().isoformat()
    series_list = fetch_weather(grid_points, start_date, end_date)

    features: list[dict[str, Any]] = []
    for (lat, lng), series in zip(grid_points, series_list):
        props: dict[str, int] = {}
        for h in range(HOURS_COUNT):
            ts = t0 + timedelta(hours=h)
            wind = series.at("wind_speed_10m", ts)
            rain = series.at("rain", ts)
            snow = series.at("snowfall", ts)
            props[f"h{h}"] = int(assess(wind, rain, snow, load_lb).level)

        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [lng, lat]},
                "properties": props,
            }
        )

    return {
        "start": _iso_utc(t0),
        "hours": HOURS_COUNT,
        "geojson": {"type": "FeatureCollection", "features": features},
    }

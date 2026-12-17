"""Fixture-backed mock responses when USE_MOCKS=1."""

import json
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from clients.openmeteo import Series

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "tests" / "fixtures"


@lru_cache(maxsize=8)
def _load_json(filename: str) -> Any:
    """Load and cache a JSON fixture from tests/fixtures."""
    return json.loads((FIXTURES_DIR / filename).read_text(encoding="utf-8"))


def mock_geocode(query: str) -> list[dict[str, Any]]:
    """Return up to 5 fixture places matching query (or top 5 if no match)."""
    places = list(_load_json("mapbox_geocode.json"))
    q = query.strip().lower()
    if not q:
        return places[:5]
    matches = [p for p in places if q in p["label"].lower()]
    return (matches or places)[:5]


def mock_directions(
    coords: Sequence[tuple[float, float]], alternatives: bool = True
) -> list[dict[str, Any]]:
    """Return fixture Mapbox routes."""
    data = _load_json("mapbox_directions.json")
    routes = list(data.get("routes", []))
    return routes if alternatives else routes[:1]


def mock_weather(
    points: Sequence[tuple[float, float]], start_date: str, end_date: str
) -> list["Series"]:
    """Build deterministic hourly Series aligned with start_date..end_date."""
    from clients.openmeteo import Series

    template = _load_json("openmeteo_forecast.json")["hourly"]
    base_wind = template["wind_speed_10m"]
    base_rain = template["rain"]
    base_snow = template["snowfall"]
    n_template = len(base_wind)

    start_dt = datetime.fromisoformat(start_date).replace(tzinfo=UTC)
    end_dt = datetime.fromisoformat(end_date).replace(tzinfo=UTC) + timedelta(hours=23)
    total_hours = max(49, int((end_dt - start_dt).total_seconds() // 3600) + 1)
    times = [
        (start_dt + timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M")
        for h in range(total_hours)
    ]

    result: list[Series] = []
    for idx, (lat, lng) in enumerate(points):
        # Slight deterministic spatial variation so different routes/corridors differ.
        lat_factor = 1.0 + ((lat - 36.0) * 0.15)
        shift = idx % 3
        wind = [
            round(max(0.0, base_wind[(h + shift) % n_template] * lat_factor), 2)
            for h in range(total_hours)
        ]
        rain = [
            round(max(0.0, base_rain[(h + shift) % n_template]), 3)
            for h in range(total_hours)
        ]
        snow = [
            round(max(0.0, base_snow[(h + shift) % n_template]), 3)
            for h in range(total_hours)
        ]
        temp_c = [
            round(12.0 - (6.0 if snow[h] > 0 else 0.0) + 3.0 * (h % 6) / 6.0, 1)
            for h in range(total_hours)
        ]
        wmo = [
            73 if snow[h] >= 0.5 else (63 if rain[h] >= 0.1 else 2)
            for h in range(total_hours)
        ]
        result.append(
            Series(
                times=times,
                variables={
                    "wind_speed_10m": wind,
                    "rain": rain,
                    "snowfall": snow,
                    "temperature_2m": temp_c,
                    "weather_code": wmo,
                },
            )
        )
    return result

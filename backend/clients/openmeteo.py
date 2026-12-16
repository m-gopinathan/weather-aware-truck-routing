"""Open-Meteo hourly forecast client with chunked parallel fetch and caching."""

import hashlib
import json
import time
from bisect import bisect_right
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from typing import Any

import requests
from django.conf import settings
from django.core.cache import cache

from clients import mock

OPENMETEO_URL = "https://api.open-meteo.com/v1/forecast"
HOURLY_VARS = "wind_speed_10m,rain,snowfall"
CHUNK_SIZE = 50
MAX_WORKERS = 2
REQUEST_TIMEOUT_S = 15
MAX_429_RETRIES = 3


def _parse_utc(ts: str) -> float:
    """Parse an ISO8601 timestamp string as UTC epoch seconds."""
    cleaned = ts.replace("Z", "+00:00")
    dt = datetime.fromisoformat(cleaned)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.timestamp()


class Series:
    """Hourly weather time series with linear interpolation and None->0 handling."""

    def __init__(
        self, times: Sequence[str], variables: dict[str, Sequence[Any]]
    ) -> None:
        self.epochs: list[float] = [_parse_utc(t) for t in times]
        self.variables: dict[str, list[float]] = {
            name: [0.0 if v is None else float(v) for v in vals]
            for name, vals in variables.items()
        }

    def at(self, var: str, timestamp: datetime) -> float:
        """Linearly interpolate variable value at UTC timestamp, clamped at ends."""
        vals = self.variables.get(var, [])
        if not self.epochs or not vals:
            return 0.0
        dt = (
            timestamp.replace(tzinfo=UTC)
            if timestamp.tzinfo is None
            else timestamp.astimezone(UTC)
        )
        t = dt.timestamp()
        if t <= self.epochs[0]:
            return vals[0]
        if t >= self.epochs[-1]:
            return vals[-1]

        idx = bisect_right(self.epochs, t) - 1
        idx = max(0, min(idx, len(self.epochs) - 2))
        t0, t1 = self.epochs[idx], self.epochs[idx + 1]
        frac = (t - t0) / (t1 - t0) if t1 > t0 else 0.0
        return vals[idx] + frac * (vals[idx + 1] - vals[idx])


def _fetch_chunk(
    chunk: Sequence[tuple[float, float]], start_date: str, end_date: str
) -> list[Series]:
    """Fetch and cache one <=50-coordinate chunk from Open-Meteo."""
    params = {
        "latitude": ",".join(f"{lat:.4f}" for lat, _ in chunk),
        "longitude": ",".join(f"{lng:.4f}" for _, lng in chunk),
        "hourly": HOURLY_VARS,
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",
        "timezone": "UTC",
        "start_date": start_date,
        "end_date": end_date,
    }
    raw_key = json.dumps(params, sort_keys=True).encode("utf-8")
    cache_key = f"openmeteo:{hashlib.md5(raw_key).hexdigest()}"
    cached = cache.get(cache_key)
    if cached is not None:
        payload = cached
    else:
        for attempt in range(MAX_429_RETRIES + 1):
            resp = requests.get(OPENMETEO_URL, params=params, timeout=REQUEST_TIMEOUT_S)
            if resp.status_code == 429 and attempt < MAX_429_RETRIES:
                retry_after = resp.headers.get("Retry-After")
                delay = (
                    float(retry_after)
                    if retry_after and retry_after.isdigit()
                    else 1.5 * (attempt + 1)
                )
                if delay <= 5.0:
                    time.sleep(delay)
                    continue
            resp.raise_for_status()
            break
        data = resp.json()
        payload = data if isinstance(data, list) else [data]
        cache.set(cache_key, payload, timeout=settings.WEATHER_CACHE_TTL)

    series_list: list[Series] = []
    for item in payload:
        hourly = item.get("hourly", {})
        times = hourly.get("time", [])
        series_list.append(
            Series(
                times=times,
                variables={
                    "wind_speed_10m": hourly.get("wind_speed_10m", []),
                    "rain": hourly.get("rain", []),
                    "snowfall": hourly.get("snowfall", []),
                },
            )
        )
    return series_list


def fetch_weather(
    points: Sequence[tuple[float, float]], start_date: str, end_date: str
) -> list[Series]:
    """Fetch hourly weather Series for [(lat, lng), ...] aligned with input points."""
    if not points:
        return []
    if settings.USE_MOCKS:
        return mock.mock_weather(points, start_date, end_date)

    chunks = [points[i : i + CHUNK_SIZE] for i in range(0, len(points), CHUNK_SIZE)]
    if len(chunks) == 1:
        return _fetch_chunk(chunks[0], start_date, end_date)

    results: list[Series] = []
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        for chunk_series in pool.map(
            lambda c: _fetch_chunk(c, start_date, end_date), chunks
        ):
            results.extend(chunk_series)
    return results

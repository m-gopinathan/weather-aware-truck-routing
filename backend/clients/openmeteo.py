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
HOURLY_VARS = "wind_speed_10m,rain,snowfall,temperature_2m,weather_code"
CHUNK_SIZE = 50
MAX_WORKERS = 4
REQUEST_TIMEOUT_S = 15
MAX_RETRIES = 2

WMO_DESCRIPTIONS: dict[int, str] = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    56: "Freezing drizzle",
    57: "Dense freezing drizzle",
    61: "Light rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Light snow",
    73: "Moderate snow",
    75: "Heavy snow",
    77: "Snow grains",
    80: "Light rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Light snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with hail",
    99: "Severe thunderstorm with hail",
}


class WeatherError(Exception):
    """Raised when Open-Meteo fails or times out."""

    def __init__(self, message: str, *, is_timeout: bool = False) -> None:
        super().__init__(message)
        self.is_timeout = is_timeout


def _parse_utc(ts: str) -> datetime:
    """Parse an ISO8601 timestamp string as a UTC datetime."""
    cleaned = ts.replace("Z", "+00:00")
    dt = datetime.fromisoformat(cleaned)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def c_to_f(temp_c: float | None) -> float | None:
    """Convert Celsius to Fahrenheit rounded to 1 decimal, preserving None."""
    if temp_c is None:
        return None
    return round(temp_c * 9.0 / 5.0 + 32.0, 1)


def describe_weather_code(code: int | None) -> str:
    """Return human-readable description for a WMO weather code."""
    if code is None:
        return "Forecast unavailable"
    return WMO_DESCRIPTIONS.get(code, f"Weather code {code}")


class Series:
    """Hourly weather time series with linear interpolation and missing-data tracking."""

    def __init__(
        self, times: Sequence[str], variables: dict[str, Sequence[Any]]
    ) -> None:
        dts = [_parse_utc(t) for t in times]
        self.epochs: list[float] = [dt.timestamp() for dt in dts]
        self.times_iso: list[str] = [
            dt.isoformat().replace("+00:00", "Z") for dt in dts
        ]
        self.variables: dict[str, list[float | None]] = {
            name: [None if v is None else float(v) for v in vals]
            for name, vals in variables.items()
        }

    @property
    def coverage_from(self) -> str | None:
        """Earliest forecast timestamp in UTC ISO format."""
        return self.times_iso[0] if self.times_iso else None

    @property
    def coverage_to(self) -> str | None:
        """Latest forecast timestamp in UTC ISO format."""
        return self.times_iso[-1] if self.times_iso else None

    def in_range(self, timestamp: datetime) -> bool:
        """Return True iff timestamp lies within the returned forecast window."""
        if not self.epochs:
            return False
        dt = (
            timestamp.replace(tzinfo=UTC)
            if timestamp.tzinfo is None
            else timestamp.astimezone(UTC)
        )
        t = dt.timestamp()
        return self.epochs[0] <= t <= self.epochs[-1]

    def at(self, var: str, timestamp: datetime) -> float | None:
        """Linearly interpolate variable value at UTC timestamp, or None if unavailable."""
        vals = self.variables.get(var, [])
        if not self.epochs or not vals or not self.in_range(timestamp):
            return None

        dt = (
            timestamp.replace(tzinfo=UTC)
            if timestamp.tzinfo is None
            else timestamp.astimezone(UTC)
        )
        t = dt.timestamp()
        if t == self.epochs[0]:
            return vals[0]
        if t == self.epochs[-1]:
            return vals[-1]

        idx = bisect_right(self.epochs, t) - 1
        idx = max(0, min(idx, len(self.epochs) - 2))
        v0, v1 = vals[idx], vals[idx + 1]
        if v0 is None or v1 is None:
            return None

        t0, t1 = self.epochs[idx], self.epochs[idx + 1]
        frac = (t - t0) / (t1 - t0) if t1 > t0 else 0.0
        return v0 + frac * (v1 - v0)

    def code_at(self, timestamp: datetime) -> int | None:
        """Return nearest-hour WMO weather code, or None if out of range."""
        vals = self.variables.get("weather_code", [])
        if not self.epochs or not vals or not self.in_range(timestamp):
            return None
        dt = (
            timestamp.replace(tzinfo=UTC)
            if timestamp.tzinfo is None
            else timestamp.astimezone(UTC)
        )
        t = dt.timestamp()
        idx = bisect_right(self.epochs, t) - 1
        idx = max(0, min(idx, len(self.epochs) - 1))
        if idx + 1 < len(self.epochs) and abs(self.epochs[idx + 1] - t) < abs(
            t - self.epochs[idx]
        ):
            idx += 1
        val = vals[idx]
        return int(val) if val is not None else None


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
        resp: requests.Response | None = None
        for attempt in range(MAX_RETRIES + 1):
            try:
                resp = requests.get(
                    OPENMETEO_URL, params=params, timeout=REQUEST_TIMEOUT_S
                )
            except requests.Timeout as exc:
                if attempt < MAX_RETRIES:
                    time.sleep(1.0 * (attempt + 1))
                    continue
                raise WeatherError(
                    f"Open-Meteo request timed out: {exc}", is_timeout=True
                ) from exc
            except requests.RequestException as exc:
                raise WeatherError(f"Open-Meteo request failed: {exc}") from exc

            if resp.status_code == 429 and attempt < MAX_RETRIES:
                retry_after = resp.headers.get("Retry-After")
                delay = (
                    float(retry_after)
                    if retry_after and retry_after.isdigit()
                    else 1.5 * (attempt + 1)
                )
                if delay <= 5.0:
                    time.sleep(delay)
                    continue
            if not resp.ok:
                raise WeatherError(
                    f"Open-Meteo HTTP {resp.status_code}: {resp.text[:200]}"
                )
            break

        assert resp is not None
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
                    "temperature_2m": hourly.get("temperature_2m", []),
                    "weather_code": hourly.get("weather_code", []),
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

"""Unit tests for Open-Meteo batching, caching, interpolation, and missing data."""

from datetime import UTC, datetime
from unittest.mock import MagicMock

import pytest
from django.core.cache import cache

from clients import openmeteo


def test_series_interpolation_out_of_range_and_nulls() -> None:
    """Series.at() interpolates in-range and returns None for out-of-range or nulls."""
    series = openmeteo.Series(
        times=["2026-12-16T12:00", "2026-12-16T13:00"],
        variables={
            "wind_speed_10m": [10.0, 20.0],
            "rain": [None, 0.4],
            "snowfall": [0.0, 0.0],
            "temperature_2m": [0.0, 10.0],
            "weather_code": [3, 61],
        },
    )
    t_mid = datetime(2026, 12, 16, 12, 30, tzinfo=UTC)
    assert series.at("wind_speed_10m", t_mid) == pytest.approx(15.0)
    assert series.at("rain", t_mid) is None
    assert openmeteo.c_to_f(series.at("temperature_2m", t_mid)) == pytest.approx(41.0)
    assert series.code_at(datetime(2026, 12, 16, 12, 40, tzinfo=UTC)) == 61

    # Out-of-range timestamps must return None (never clamp to current weather).
    assert (
        series.at("wind_speed_10m", datetime(2026, 12, 16, 11, 0, tzinfo=UTC)) is None
    )
    assert (
        series.at("wind_speed_10m", datetime(2026, 12, 16, 14, 0, tzinfo=UTC)) is None
    )
    assert series.coverage_from == "2026-12-16T12:00:00Z"
    assert series.coverage_to == "2026-12-16T13:00:00Z"


def test_fetch_weather_chunks_of_50_and_cache(
    monkeypatch: pytest.MonkeyPatch, settings: pytest.fixture
) -> None:
    """fetch_weather() batches into chunks of 50 and caches each chunk."""
    settings.USE_MOCKS = False
    cache.clear()
    chunk_sizes: list[int] = []

    def fake_get(url, params=None, timeout=15):
        n = len(params["latitude"].split(","))
        chunk_sizes.append(n)
        resp = MagicMock()
        resp.status_code = 200
        resp.ok = True
        item = {
            "hourly": {
                "time": ["2026-12-16T12:00", "2026-12-16T13:00"],
                "wind_speed_10m": [12.0, 14.0],
                "rain": [0.0, 0.0],
                "snowfall": [0.0, 0.0],
                "temperature_2m": [10.0, 11.0],
                "weather_code": [0, 1],
            }
        }
        resp.json.return_value = item if n == 1 else [item] * n
        return resp

    monkeypatch.setattr(openmeteo.requests, "get", fake_get)
    pts = [(35.0 + i * 0.01, -90.0) for i in range(65)]
    series = openmeteo.fetch_weather(pts, "2026-12-16", "2026-12-17")
    assert len(series) == 65
    assert sorted(chunk_sizes) == [15, 50]

    # Repeat call uses cache -> no extra HTTP calls.
    calls_before = len(chunk_sizes)
    openmeteo.fetch_weather(pts, "2026-12-16", "2026-12-17")
    assert len(chunk_sizes) == calls_before

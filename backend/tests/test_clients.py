"""Unit tests for Mapbox, Open-Meteo, and mock clients."""

from datetime import UTC, datetime
from unittest.mock import MagicMock

import pytest
from django.core.cache import cache

from clients import mapbox, openmeteo


def test_summarize_top_two_roads() -> None:
    """summarize() returns top two refs/names ordered by step distance."""
    route = {
        "legs": [
            {
                "steps": [
                    {"ref": "I-40 E", "name": "Interstate 40", "distance": 50000},
                    {"ref": "", "name": "Main St", "distance": 1000},
                    {"ref": "I-81 N", "name": "Interstate 81", "distance": 30000},
                ]
            }
        ]
    }
    assert mapbox.summarize(route) == "via I-40 E, I-81 N"
    assert mapbox.summarize({"legs": []}) == "Direct route"


def test_ensure_three_adds_distinct_detours(
    monkeypatch: pytest.MonkeyPatch, settings: pytest.fixture
) -> None:
    """ensure_three() probes perpendicular detours and adds distinct routes."""
    settings.USE_MOCKS = False
    base_coords = [[-90.0, 35.0 + i * 0.01] for i in range(25)]
    north_coords = [[-90.0 + 0.5, 35.0 + i * 0.01] for i in range(25)]
    south_coords = [[-90.0 - 0.5, 35.0 + i * 0.01] for i in range(25)]

    detour_calls = [
        [{"geometry": {"coordinates": north_coords}}],
        [{"geometry": {"coordinates": south_coords}}],
    ]

    def fake_directions(coords, alternatives=True):
        return detour_calls.pop(0)

    monkeypatch.setattr(mapbox, "directions", fake_directions)
    routes, notice = mapbox.ensure_three(
        (-90.0, 35.0),
        (-90.0, 35.24),
        [{"geometry": {"coordinates": base_coords}}],
    )
    assert len(routes) == 3
    assert notice is None


def test_ensure_three_rejects_overlapping_and_sets_notice(
    monkeypatch: pytest.MonkeyPatch, settings: pytest.fixture
) -> None:
    """ensure_three() rejects overlapping detours and returns a notice if <3."""
    settings.USE_MOCKS = False
    base_coords = [[-90.0, 35.0 + i * 0.01] for i in range(25)]

    monkeypatch.setattr(
        mapbox,
        "directions",
        lambda coords, alternatives=True: [{"geometry": {"coordinates": base_coords}}],
    )
    routes, notice = mapbox.ensure_three(
        (-90.0, 35.0),
        (-90.0, 35.24),
        [{"geometry": {"coordinates": base_coords}}],
    )
    assert len(routes) == 1
    assert notice is not None
    assert "Only 1 distinct route(s)" in notice


def test_series_interpolation_and_null_handling() -> None:
    """Series.at() linearly interpolates, clamps ends, and treats None as 0."""
    series = openmeteo.Series(
        times=["2026-12-16T12:00", "2026-12-16T13:00"],
        variables={
            "wind_speed_10m": [10.0, 20.0],
            "rain": [None, 0.4],
            "snowfall": [0.0, 0.0],
        },
    )
    t_mid = datetime(2026, 12, 16, 12, 30, tzinfo=UTC)
    assert series.at("wind_speed_10m", t_mid) == pytest.approx(15.0)
    assert series.at("rain", t_mid) is None
    assert (
        series.at("wind_speed_10m", datetime(2026, 12, 16, 11, 0, tzinfo=UTC)) is None
    )
    assert (
        series.at("wind_speed_10m", datetime(2026, 12, 16, 14, 0, tzinfo=UTC)) is None
    )


def test_fetch_weather_single_dict_normalisation_and_cache(
    monkeypatch: pytest.MonkeyPatch, settings: pytest.fixture
) -> None:
    """fetch_weather() normalises single-dict responses and caches chunks."""
    settings.USE_MOCKS = False
    cache.clear()
    calls = 0

    def fake_get(url, params=None, timeout=15):
        nonlocal calls
        calls += 1
        resp = MagicMock()
        resp.status_code = 200
        resp.ok = True
        resp.raise_for_status.return_value = None
        resp.json.return_value = {
            "hourly": {
                "time": ["2026-12-16T12:00", "2026-12-16T13:00"],
                "wind_speed_10m": [12.0, 14.0],
                "rain": [0.0, 0.0],
                "snowfall": [0.0, 0.0],
            }
        }
        return resp

    monkeypatch.setattr(openmeteo.requests, "get", fake_get)
    pts = [(36.16, -86.78)]
    s1 = openmeteo.fetch_weather(pts, "2026-12-16", "2026-12-17")
    s2 = openmeteo.fetch_weather(pts, "2026-12-16", "2026-12-17")
    assert len(s1) == 1
    assert len(s2) == 1
    assert calls == 1


def test_mock_mode_clients(settings: pytest.fixture) -> None:
    """USE_MOCKS=1 serves fixture geocode, 3 directions, and weather Series."""
    settings.USE_MOCKS = True
    places = mapbox.geocode("Nashville")
    assert len(places) >= 1
    assert places[0]["label"].startswith("Nashville")

    routes = mapbox.directions([(-86.7816, 36.1627), (-82.5515, 35.5951)])
    assert len(routes) == 3

    series = openmeteo.fetch_weather(
        [(36.16, -86.78), (35.96, -83.92)], "2026-12-16", "2026-12-18"
    )
    assert len(series) == 2
    val = series[0].at("wind_speed_10m", datetime(2026, 12, 16, 5, 0, tzinfo=UTC))
    assert val > 0.0

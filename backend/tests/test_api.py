"""End-to-end API integration tests using USE_MOCKS=1 fixtures."""

from datetime import UTC, datetime, timedelta

import pytest
from rest_framework.test import APIClient

from clients.openmeteo import WeatherError
from clients.routing.base import RoutingError


def _valid_payload(hours_ahead: int = 1, **overrides) -> dict:
    dep = (datetime.now(UTC) + timedelta(hours=hours_ahead)).isoformat()
    payload = {
        "origin": {
            "lat": 36.1627,
            "lng": -86.7816,
            "label": "Nashville, Tennessee, United States",
        },
        "destination": {
            "lat": 35.5951,
            "lng": -82.5515,
            "label": "Asheville, North Carolina, United States",
        },
        "departure": dep,
        "load_lb": 45000,
        "interval": "auto",
    }
    payload.update(overrides)
    return payload


def test_geocode_endpoint_and_validation(settings: pytest.fixture) -> None:
    """GET /api/geocode/ enforces q, <3 char empty list, and returns up to 5 places."""
    settings.USE_MOCKS = True
    client = APIClient()

    bad = client.get("/api/geocode/")
    assert bad.status_code == 400
    assert "error" in bad.json()

    short = client.get("/api/geocode/?q=na")
    assert short.status_code == 200
    assert short.json() == []

    ok = client.get("/api/geocode/?q=Nashville")
    assert ok.status_code == 200
    data = ok.json()
    assert 1 <= len(data) <= 5
    assert {"label", "lat", "lng"}.issubset(data[0].keys())


def test_analyze_end_to_end_with_mocks(settings: pytest.fixture) -> None:
    """POST /api/analyze/ returns Spotter schema: trip, 3 routes, ETAs, recommendation."""
    settings.USE_MOCKS = True
    client = APIClient()

    resp = client.post("/api/analyze/", data=_valid_payload(), format="json")
    assert resp.status_code == 200
    body = resp.json()

    assert body["trip"]["provider"] == "mock"
    assert body["trip"]["forecast_coverage"]["complete"] is True
    assert isinstance(body["notices"], list)

    routes = body["routes"]
    assert len(routes) == 3

    route_ids = {r["id"] for r in routes}
    rec = body["recommendation"]
    assert rec["best_id"] in route_ids
    assert set(rec["ranking"]) == route_ids
    assert isinstance(rec["reason"], str) and rec["reason"]
    assert isinstance(rec["all_blocked"], bool)
    assert isinstance(rec["unsafe_ids"], list)

    for route in routes:
        assert route["distance_mi"] > 0
        assert route["duration_s"] > 0
        assert route["checkpoint_count"] == len(route["checkpoints"])
        assert "classification" in route["metrics"]
        assert "UNKNOWN" in route["metrics"]["miles_by_level"]
        assert len(route["risk_segments"]) >= 1

        etas = [datetime.fromisoformat(cp["eta"]) for cp in route["checkpoints"]]
        assert etas == sorted(etas)
        assert etas[-1] > etas[0]

        for cp in route["checkpoints"]:
            assert 0 <= cp["level"] <= 4
            assert 0 <= cp["base_level"] <= 4
            assert cp["weather"]["available"] is True
            assert cp["weather"]["temp_f"] is not None
            assert cp["weather"]["description"] != ""


@pytest.mark.parametrize(
    "overrides",
    [
        {"departure": (datetime.now(UTC) - timedelta(hours=2)).isoformat()},
        {"departure": (datetime.now(UTC) + timedelta(days=15)).isoformat()},
        {"load_lb": 0},
        {"load_lb": 80_001},
        {"interval": "15"},
        {
            "destination": {
                "lat": 36.1627,
                "lng": -86.7816,
                "label": "Nashville, Tennessee, United States",
            }
        },
    ],
)
def test_analyze_validation_errors(settings: pytest.fixture, overrides: dict) -> None:
    """POST /api/analyze/ returns 400 {"error": ...} on invalid inputs."""
    settings.USE_MOCKS = True
    client = APIClient()
    resp = client.post("/api/analyze/", data=_valid_payload(**overrides), format="json")
    assert resp.status_code == 400
    assert "error" in resp.json()


def test_analyze_upstream_error_and_timeout(
    monkeypatch: pytest.MonkeyPatch, settings: pytest.fixture
) -> None:
    """RoutingError/WeatherError return 502, or 504 on timeout."""
    settings.USE_MOCKS = True
    client = APIClient()

    monkeypatch.setattr(
        "services.analysis.build_routes",
        lambda *args, **kwargs: (_ for _ in ()).throw(RoutingError("ORS down")),
    )
    resp_502 = client.post("/api/analyze/", data=_valid_payload(), format="json")
    assert resp_502.status_code == 502
    assert "error" in resp_502.json()

    monkeypatch.setattr(
        "services.analysis.build_routes",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            WeatherError("Open-Meteo timeout", is_timeout=True)
        ),
    )
    resp_504 = client.post("/api/analyze/", data=_valid_payload(), format="json")
    assert resp_504.status_code == 504
    assert "error" in resp_504.json()


def test_heatmap_end_to_end_with_mocks(settings: pytest.fixture) -> None:
    """POST /api/heatmap/ returns 49 hours of h/w/r/s GeoJSON risk points."""
    settings.USE_MOCKS = True
    client = APIClient()

    resp = client.post("/api/heatmap/", data=_valid_payload(), format="json")
    assert resp.status_code == 200
    body = resp.json()

    assert body["hours"] == 49
    assert body["start"].endswith(":00:00Z")
    assert body["unavailable_hours"] == []
    geojson = body["geojson"]
    assert geojson["type"] == "FeatureCollection"
    features = geojson["features"]
    assert len(features) > 10

    for feat in features:
        assert feat["type"] == "Feature"
        assert feat["geometry"]["type"] == "Point"
        assert len(feat["geometry"]["coordinates"]) == 2
        props = feat["properties"]
        for h in range(49):
            assert 0 <= props[f"h{h}"] <= 4
            assert props[f"w{h}"] is not None
            assert props[f"r{h}"] is not None
            assert props[f"s{h}"] is not None


def test_heatmap_marks_out_of_range_hours_unavailable(
    monkeypatch: pytest.MonkeyPatch, settings: pytest.fixture
) -> None:
    """Out-of-range forecast hours are marked -1 (never fabricated)."""
    from clients.openmeteo import Series

    settings.USE_MOCKS = True
    dep = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)
    # Only return 2 hours of forecast coverage -> hours 2..48 must be unavailable (-1).
    monkeypatch.setattr(
        "services.heatmap.fetch_weather",
        lambda pts, s, e: [
            Series(
                times=["2026-12-18T12:00", "2026-12-18T13:00"],
                variables={
                    "wind_speed_10m": [10.0, 12.0],
                    "rain": [0.0, 0.0],
                    "snowfall": [0.0, 0.0],
                    "temperature_2m": [10.0, 11.0],
                    "weather_code": [0, 1],
                },
            )
            for _ in pts
        ],
    )
    from services.heatmap import build_heatmap

    res = build_heatmap(
        {"lat": 36.1627, "lng": -86.7816, "label": "Nashville"},
        {"lat": 35.5951, "lng": -82.5515, "label": "Asheville"},
        dep,
        45000,
    )
    assert res["unavailable_hours"] == list(range(2, 49))
    props = res["geojson"]["features"][0]["properties"]
    assert props["h0"] == 0
    assert props["h2"] == -1
    assert props["w2"] is None

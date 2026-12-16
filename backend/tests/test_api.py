"""End-to-end API tests using USE_MOCKS=1 fixtures."""

from datetime import UTC, datetime, timedelta

import pytest
import requests
from rest_framework.test import APIClient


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
    """GET /api/geocode/ returns places for valid q and 400 when q is empty."""
    settings.USE_MOCKS = True
    client = APIClient()

    bad = client.get("/api/geocode/")
    assert bad.status_code == 400

    ok = client.get("/api/geocode/?q=Nashville")
    assert ok.status_code == 200
    data = ok.json()
    assert 1 <= len(data) <= 5
    assert {"label", "lat", "lng"}.issubset(data[0].keys())


def test_analyze_end_to_end_with_mocks(settings: pytest.fixture) -> None:
    """POST /api/analyze/ returns 3 routes, increasing ETAs, valid levels, and recommendation."""
    settings.USE_MOCKS = True
    client = APIClient()

    resp = client.post("/api/analyze/", data=_valid_payload(), format="json")
    assert resp.status_code == 200
    body = resp.json()

    routes = body["routes"]
    assert len(routes) == 3

    route_ids = {r["id"] for r in routes}
    rec = body["recommendation"]
    assert rec["best_id"] in route_ids
    assert set(rec["ranking"]) == route_ids
    assert isinstance(rec["reason"], str) and rec["reason"]
    assert isinstance(rec["all_blocked"], bool)

    for route in routes:
        assert route["distance_mi"] > 0
        assert route["duration_s"] > 0
        assert len(route["checkpoints"]) >= 2
        assert len(route["risk_segments"]) >= 1

        etas = [datetime.fromisoformat(cp["eta"]) for cp in route["checkpoints"]]
        assert etas == sorted(etas)
        assert etas[-1] > etas[0]

        for cp in route["checkpoints"]:
            assert 0 <= cp["level"] <= 4
        for seg in route["risk_segments"]:
            assert 0 <= seg["level"] <= 4
            assert len(seg["coords"]) >= 2


@pytest.mark.parametrize(
    "overrides",
    [
        {"departure": (datetime.now(UTC) - timedelta(hours=2)).isoformat()},
        {"departure": (datetime.now(UTC) + timedelta(days=15)).isoformat()},
        {"load_lb": 0},
        {"load_lb": 80_001},
        {"interval": "15"},
    ],
)
def test_analyze_validation_errors(settings: pytest.fixture, overrides: dict) -> None:
    """POST /api/analyze/ rejects out-of-range departure, load_lb, or interval."""
    settings.USE_MOCKS = True
    client = APIClient()
    resp = client.post("/api/analyze/", data=_valid_payload(**overrides), format="json")
    assert resp.status_code == 400


def test_analyze_upstream_error_returns_502(
    monkeypatch: pytest.MonkeyPatch, settings: pytest.fixture
) -> None:
    """Upstream RequestException during /api/analyze/ returns HTTP 502."""
    settings.USE_MOCKS = True
    monkeypatch.setattr(
        "services.analysis.directions",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            requests.RequestException("Mapbox timeout")
        ),
    )
    client = APIClient()
    resp = client.post("/api/analyze/", data=_valid_payload(), format="json")
    assert resp.status_code == 502
    assert "error" in resp.json()


def test_heatmap_end_to_end_with_mocks(settings: pytest.fixture) -> None:
    """POST /api/heatmap/ returns 49 hours of precomputed GeoJSON risk points."""
    settings.USE_MOCKS = True
    client = APIClient()

    resp = client.post("/api/heatmap/", data=_valid_payload(), format="json")
    assert resp.status_code == 200
    body = resp.json()

    assert body["hours"] == 49
    assert body["start"].endswith(":00:00Z")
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
            key = f"h{h}"
            assert key in props
            assert 0 <= props[key] <= 4

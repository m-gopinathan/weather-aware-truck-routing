"""Unit tests for routing adapters, routes_builder, and geocoding adapters."""

import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from django.core.cache import cache

from clients.geocode import base as geocode_base
from clients.routing.base import RawRoute, RoutingError
from clients.routing.ors import parse_ors_response
from clients.routing.osrm import parse_osrm_response
from services import routes_builder

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def test_parse_ors_and_osrm_fixtures() -> None:
    """ORS and OSRM parsers produce RawRoutes with valid Profiles."""
    ors_data = json.loads(
        (FIXTURES_DIR / "ors_directions.json").read_text(encoding="utf-8")
    )
    ors_routes = parse_ors_response(ors_data)
    assert len(ors_routes) == 1
    assert ors_routes[0].truck_factor == 1.0
    assert "I-40 E" in ors_routes[0].summary
    ors_profile = ors_routes[0].to_profile()
    assert ors_profile.total_mi == pytest.approx(458300.0 / 1609.344)

    osrm_data = json.loads(
        (FIXTURES_DIR / "mapbox_directions.json").read_text(encoding="utf-8")
    )
    osrm_routes = parse_osrm_response(osrm_data)
    assert len(osrm_routes) == 3
    assert osrm_routes[0].truck_factor == pytest.approx(1.12)
    osrm_profile = osrm_routes[0].to_profile()
    assert osrm_profile.total_mi > 250.0


def test_via_point_generation_radiuses_and_detour_rejection(
    settings: pytest.fixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """routes_builder sends via_radiuses=-1, rejects overlaps/long detours, and caches."""
    settings.USE_MOCKS = False
    settings.ROUTING_PROVIDER = "ors"
    settings.ROUTING_FALLBACKS = []
    cache.clear()

    base_coords = [[-90.0, 35.0 + i * 0.02] for i in range(25)]
    north_coords = [[-89.4, 35.0 + i * 0.02] for i in range(25)]
    south_coords = [[-90.6, 35.0 + i * 0.02] for i in range(25)]

    calls: list[dict] = []

    class FakeORS:
        def directions(self, waypoints, *, via_radiuses=None, alternatives=False):
            calls.append({"waypoints": waypoints, "via_radiuses": via_radiuses})
            if len(waypoints) == 2:
                return [
                    RawRoute(
                        coords=base_coords,
                        distance_m=100_000.0,
                        duration_s=3600.0,
                        summary="via I-55",
                        truck_factor=1.0,
                    )
                ]
            via_lng = waypoints[1][0]
            if via_lng > -90.0:
                # First detour attempt too long (>1.5x shortest), second accepted
                if len(calls) == 2:
                    return [
                        RawRoute(
                            coords=north_coords,
                            distance_m=200_000.0,
                            duration_s=7200.0,
                            summary="via Too Long",
                            truck_factor=1.0,
                        )
                    ]
                return [
                    RawRoute(
                        coords=north_coords,
                        distance_m=120_000.0,
                        duration_s=4200.0,
                        summary="via North",
                        truck_factor=1.0,
                    )
                ]
            return [
                RawRoute(
                    coords=south_coords,
                    distance_m=125_000.0,
                    duration_s=4300.0,
                    summary="via South",
                    truck_factor=1.0,
                )
            ]

    monkeypatch.setitem(routes_builder.ADAPTERS, "ors", FakeORS())
    routes, provider, notices = routes_builder.build_routes(
        (-90.0, 35.0), (-90.0, 35.48)
    )
    assert provider == "ors"
    assert len(routes) == 3
    assert notices == []
    assert any(
        c["via_radiuses"] == [-1, -1, -1] for c in calls if len(c["waypoints"]) == 3
    )

    # Second call hits 6h cache with zero new adapter calls.
    call_count_before = len(calls)
    routes_cached, _, _ = routes_builder.build_routes((-90.0, 35.0), (-90.0, 35.48))
    assert len(routes_cached) == 3
    assert len(calls) == call_count_before


def test_fewer_than_three_emits_notice(
    settings: pytest.fixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """routes_builder emits a notice when <3 distinct routes exist."""
    settings.USE_MOCKS = False
    settings.ROUTING_PROVIDER = "ors"
    settings.ROUTING_FALLBACKS = []
    cache.clear()

    base_coords = [[-90.0, 35.0 + i * 0.02] for i in range(25)]

    class SingleRouteORS:
        def directions(self, waypoints, *, via_radiuses=None, alternatives=False):
            return [
                RawRoute(
                    coords=base_coords,
                    distance_m=100_000.0,
                    duration_s=3600.0,
                    summary="via I-55",
                    truck_factor=1.0,
                )
            ]

    monkeypatch.setitem(routes_builder.ADAPTERS, "ors", SingleRouteORS())
    routes, _, notices = routes_builder.build_routes((-90.0, 35.0), (-90.0, 35.48))
    assert len(routes) == 1
    assert len(notices) == 1
    assert "Only 1 distinct route(s)" in notices[0]


def test_429_fallback_from_ors_to_osrm(
    settings: pytest.fixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """On ORS 429, build_routes falls back to OSRM and adds a fallback notice."""
    settings.USE_MOCKS = False
    settings.ROUTING_PROVIDER = "ors"
    settings.ROUTING_FALLBACKS = ["osrm", "mock"]
    cache.clear()

    class RateLimitedORS:
        def directions(self, waypoints, *, via_radiuses=None, alternatives=False):
            raise RoutingError("ORS 429", is_rate_limit=True)

    monkeypatch.setitem(routes_builder.ADAPTERS, "ors", RateLimitedORS())
    monkeypatch.setitem(
        routes_builder.ADAPTERS, "osrm", routes_builder.ADAPTERS["mock"]
    )
    routes, provider, notices = routes_builder.build_routes(
        (-86.7816, 36.1627), (-82.5515, 35.5951)
    )
    assert provider == "osrm"
    assert len(routes) == 3
    assert any("OSRM fallback" in n for n in notices)


def test_geocode_min_length_and_cache(
    settings: pytest.fixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """geocode() requires >=3 chars and caches live results for 24h."""
    settings.USE_MOCKS = False
    settings.GEOCODER = "photon"
    cache.clear()

    assert geocode_base.geocode("ab") == []

    calls = 0

    def fake_photon(q: str, limit: int = 5):
        nonlocal calls
        calls += 1
        return [{"label": "Nashville, TN, USA", "lat": 36.16, "lng": -86.78}]

    monkeypatch.setattr("clients.geocode.photon.autocomplete", fake_photon)
    r1 = geocode_base.geocode("Nashville")
    r2 = geocode_base.geocode("nashville")
    assert len(r1) == 1
    assert r1 == r2
    assert calls == 1


def test_ors_adapter_sends_optional_truck_restrictions(
    settings: pytest.fixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ORS adapter includes restrictions only when env weight/height are set."""
    from clients.routing.ors import ORSRoutingAdapter

    settings.ORS_API_KEY = "test-key"
    settings.ORS_TRUCK_WEIGHT_T = "36"
    settings.ORS_TRUCK_HEIGHT_M = ""
    cache.clear()

    captured: dict = {}

    def fake_post(url, json=None, headers=None, timeout=12):
        captured["json"] = json
        resp = MagicMock()
        resp.status_code = 200
        resp.ok = True
        resp.json.return_value = {"type": "FeatureCollection", "features": []}
        return resp

    monkeypatch.setattr("clients.routing.ors.requests.post", fake_post)
    ORSRoutingAdapter().directions([(-86.78, 36.16), (-82.55, 35.59)])
    assert captured["json"]["options"] == {
        "profile_params": {"restrictions": {"weight": 36.0}}
    }

"""Fixture-backed mock routing adapter."""

import json
from collections.abc import Sequence
from functools import lru_cache
from pathlib import Path
from typing import Any

from clients.routing.base import RawRoute
from clients.routing.osrm import parse_osrm_response

FIXTURES_DIR = Path(__file__).resolve().parent.parent.parent / "tests" / "fixtures"


@lru_cache(maxsize=4)
def _load_fixture() -> dict[str, Any]:
    return json.loads(
        (FIXTURES_DIR / "mapbox_directions.json").read_text(encoding="utf-8")
    )


class MockRoutingAdapter:
    """Serve recorded 3-route fixtures without network calls."""

    def directions(
        self,
        waypoints: Sequence[tuple[float, float]],
        *,
        via_radiuses: Sequence[int] | None = None,
        alternatives: bool = False,
    ) -> list[RawRoute]:
        """Return recorded fixture routes."""
        routes = parse_osrm_response(_load_fixture())
        return routes if alternatives else routes[:1]

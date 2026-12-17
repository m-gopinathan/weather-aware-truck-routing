"""Routing adapter base types and helpers."""

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from core.geometry import TRUCK_FACTOR, Profile


class RoutingError(Exception):
    """Raised when a routing provider fails, times out, or rate-limits."""

    def __init__(
        self,
        message: str,
        *,
        is_timeout: bool = False,
        is_rate_limit: bool = False,
    ) -> None:
        super().__init__(message)
        self.is_timeout = is_timeout
        self.is_rate_limit = is_rate_limit


@dataclass(frozen=True)
class RawRoute:
    """Normalized route returned by any routing adapter."""

    coords: list[list[float]]
    distance_m: float
    duration_s: float
    summary: str
    truck_factor: float = TRUCK_FACTOR
    anchors: list[tuple[int, int, float, float]] | None = None
    distances_m: list[float] | None = None
    durations_s: list[float] | None = None

    def to_profile(self) -> Profile:
        """Build a cumulative Profile using the provider's best timing data."""
        if self.distances_m is not None and self.durations_s is not None:
            return Profile.from_osrm(
                self.coords,
                self.distances_m,
                self.durations_s,
                truck_factor=self.truck_factor,
            )
        return Profile.from_ors_anchors(
            self.coords,
            self.anchors or [],
            truck_factor=self.truck_factor,
        )


class RoutingAdapter(Protocol):
    """Protocol implemented by ORS, OSRM, and mock routing adapters."""

    def directions(
        self,
        waypoints: Sequence[tuple[float, float]],
        *,
        via_radiuses: Sequence[int] | None = None,
        alternatives: bool = False,
    ) -> list[RawRoute]:
        """Return candidate routes for [(lng, lat), ...]."""
        ...


def summarize_steps(steps: Sequence[dict[str, Any]]) -> str:
    """Summarize a route by its top two road refs/names by step distance."""
    totals: dict[str, float] = defaultdict(float)
    for step in steps:
        label = step.get("ref") or step.get("name") or ""
        label_str = str(label).strip()
        if label_str and label_str != "-":
            totals[label_str] += float(step.get("distance", 0.0))
    if not totals:
        return "Direct route"
    top = sorted(totals.items(), key=lambda item: item[1], reverse=True)[:2]
    return "via " + ", ".join(name for name, _ in top)

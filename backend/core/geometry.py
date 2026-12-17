"""Route geometry, profile interpolation, checkpoint sampling, and spatial helpers."""

import math
from bisect import bisect_right
from collections.abc import Sequence
from dataclasses import dataclass

TRUCK_FACTOR = 1.12
M_PER_MI = 1609.344
EARTH_RADIUS_MI = 3958.7613
AUTO_SHORT_MI = 150.0
AUTO_LONG_MI = 500.0
MIN_END_GAP_MI = 0.5
OVERLAP_SAMPLE_STEP = 20
OVERLAP_THRESHOLD_MI = 0.3

Coord = Sequence[float]


def haversine_mi(lng1: float, lat1: float, lng2: float, lat2: float) -> float:
    """Compute great-circle distance in miles between two (lng, lat) points."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = (
        math.sin(dphi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    )
    return 2.0 * EARTH_RADIUS_MI * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


@dataclass(frozen=True)
class Profile:
    """Cumulative distance (miles) and duration (seconds) along a route polyline."""

    coords: list[list[float]]
    cum_mi: list[float]
    cum_sec: list[float]

    @property
    def total_mi(self) -> float:
        """Total route distance in miles."""
        return self.cum_mi[-1] if self.cum_mi else 0.0

    @property
    def total_sec(self) -> float:
        """Total route duration in seconds."""
        return self.cum_sec[-1] if self.cum_sec else 0.0

    @classmethod
    def from_osrm(
        cls,
        coords: Sequence[Coord],
        distances_m: Sequence[float],
        durations_s: Sequence[float],
        truck_factor: float = TRUCK_FACTOR,
    ) -> "Profile":
        """Build a Profile from OSRM/Mapbox per-coordinate distance & duration annotations."""
        pts = [[float(c[0]), float(c[1])] for c in coords]
        cum_mi = [0.0]
        cum_sec = [0.0]
        for dist_m, dur_s in zip(distances_m, durations_s):
            cum_mi.append(cum_mi[-1] + float(dist_m) / M_PER_MI)
            cum_sec.append(cum_sec[-1] + float(dur_s) * truck_factor)
        return cls(coords=pts, cum_mi=cum_mi, cum_sec=cum_sec)

    # Alias kept for backward compatibility with legacy callers until Phase 6.
    from_mapbox = from_osrm

    @classmethod
    def from_ors_anchors(
        cls,
        coords: Sequence[Coord],
        anchors: Sequence[tuple[int, int, float, float]],
        truck_factor: float = 1.0,
    ) -> "Profile":
        """Build a Profile from ORS step anchors (start_idx, end_idx, dist_m, dur_s).

        Between each step's way_points [start_idx, end_idx], step distance and duration
        are distributed across intermediate segments proportionally to haversine length.
        """
        pts = [[float(c[0]), float(c[1])] for c in coords]
        n = len(pts)
        if n == 0:
            return cls(coords=[], cum_mi=[], cum_sec=[])
        if n == 1:
            return cls(coords=pts, cum_mi=[0.0], cum_sec=[0.0])

        seg_mi = [0.0] * (n - 1)
        seg_sec = [0.0] * (n - 1)

        for start_idx, end_idx, step_dist_m, step_dur_s in anchors:
            lo = max(0, start_idx)
            hi = min(n - 1, end_idx)
            if hi <= lo:
                continue
            havs = [
                haversine_mi(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1])
                for i in range(lo, hi)
            ]
            total_hav = sum(havs)
            step_mi = float(step_dist_m) / M_PER_MI
            step_sec = float(step_dur_s) * truck_factor
            count = hi - lo
            for offset, h in enumerate(havs):
                frac = (h / total_hav) if total_hav > 0.0 else (1.0 / count)
                seg_mi[lo + offset] = step_mi * frac
                seg_sec[lo + offset] = step_sec * frac

        cum_mi = [0.0]
        cum_sec = [0.0]
        for d, t in zip(seg_mi, seg_sec):
            cum_mi.append(cum_mi[-1] + d)
            cum_sec.append(cum_sec[-1] + t)
        return cls(coords=pts, cum_mi=cum_mi, cum_sec=cum_sec)


def locate(profile: Profile, mile: float) -> tuple[float, float, float]:
    """Interpolate (lng, lat, seconds_from_start) at a given milepost along a profile."""
    if not profile.coords:
        raise ValueError("Profile has no coordinates")
    if len(profile.coords) == 1 or mile <= 0.0:
        lng, lat = profile.coords[0]
        return lng, lat, 0.0
    if mile >= profile.total_mi:
        lng, lat = profile.coords[-1]
        return lng, lat, profile.total_sec

    idx = bisect_right(profile.cum_mi, mile) - 1
    idx = max(0, min(idx, len(profile.coords) - 2))
    d0, d1 = profile.cum_mi[idx], profile.cum_mi[idx + 1]
    frac = (mile - d0) / (d1 - d0) if d1 > d0 else 0.0

    lng0, lat0 = profile.coords[idx]
    lng1, lat1 = profile.coords[idx + 1]
    t0, t1 = profile.cum_sec[idx], profile.cum_sec[idx + 1]

    lng = lng0 + frac * (lng1 - lng0)
    lat = lat0 + frac * (lat1 - lat0)
    sec = t0 + frac * (t1 - t0)
    return lng, lat, sec


def miles_to_destination(total_mi: float, mile: float) -> float:
    """Return remaining miles from the given milepost to the destination."""
    return max(0.0, total_mi - mile)


def auto_interval(total_mi: float) -> int:
    """Choose checkpoint spacing in miles based on total route length."""
    if total_mi < AUTO_SHORT_MI:
        return 10
    if total_mi <= AUTO_LONG_MI:
        return 25
    return 50


def checkpoint_miles(total_mi: float, step: int) -> list[float]:
    """Generate unique checkpoint mileposts including mile 0 and destination."""
    if step <= 0:
        raise ValueError("step must be positive")
    if total_mi <= 0.0:
        return [0.0]

    miles = [float(m) for m in range(0, int(total_mi), step)]
    if not miles:
        miles = [0.0]
    remaining = total_mi - miles[-1]
    if remaining > MIN_END_GAP_MI:
        miles.append(float(total_mi))
    elif len(miles) > 1:
        miles[-1] = float(total_mi)
    elif remaining > 0.0:
        miles.append(float(total_mi))

    # Deduplicate while preserving order in case of exact float boundary match.
    deduped: list[float] = []
    for m in miles:
        if not deduped or abs(m - deduped[-1]) > 1e-9:
            deduped.append(m)
    return deduped


def segment_bounds(
    miles: Sequence[float], total_mi: float | None = None
) -> list[tuple[float, float]]:
    """Assign each checkpoint the stretch halfway to its neighbours."""
    if not miles:
        return []
    end = float(total_mi) if total_mi is not None else float(miles[-1])
    bounds: list[tuple[float, float]] = []
    for i, m in enumerate(miles):
        lo = 0.0 if i == 0 else (miles[i - 1] + m) / 2.0
        hi = end if i == len(miles) - 1 else (m + miles[i + 1]) / 2.0
        bounds.append((lo, hi))
    return bounds


def bearing(lng1: float, lat1: float, lng2: float, lat2: float) -> float:
    """Compute initial forward bearing in degrees [0, 360) from point 1 to point 2."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dlon = math.radians(lng2 - lng1)
    y = math.sin(dlon) * math.cos(phi2)
    x = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(
        dlon
    )
    return (math.degrees(math.atan2(y, x)) + 360.0) % 360.0


def offset_point(
    lng: float, lat: float, bearing_deg: float, dist_mi: float
) -> tuple[float, float]:
    """Compute destination (lng, lat) given start, bearing (deg), and distance (mi)."""
    ang_dist = dist_mi / EARTH_RADIUS_MI
    brng = math.radians(bearing_deg)
    phi1 = math.radians(lat)
    lam1 = math.radians(lng)

    sin_phi2 = math.sin(phi1) * math.cos(ang_dist) + math.cos(phi1) * math.sin(
        ang_dist
    ) * math.cos(brng)
    phi2 = math.asin(max(-1.0, min(1.0, sin_phi2)))
    lam2 = lam1 + math.atan2(
        math.sin(brng) * math.sin(ang_dist) * math.cos(phi1),
        math.cos(ang_dist) - math.sin(phi1) * math.sin(phi2),
    )
    return math.degrees(lam2), math.degrees(phi2)


def overlap_ratio(route_a: Sequence[Coord], route_b: Sequence[Coord]) -> float:
    """Fraction of sampled points of route_a within 0.3 mi of sampled points of route_b."""
    if not route_a or not route_b:
        return 0.0
    sample_a = route_a[::OVERLAP_SAMPLE_STEP]
    sample_b = route_b[::OVERLAP_SAMPLE_STEP]
    if not sample_a:
        return 0.0
    hits = 0
    for pa in sample_a:
        if any(
            haversine_mi(pa[0], pa[1], pb[0], pb[1]) <= OVERLAP_THRESHOLD_MI
            for pb in sample_b
        ):
            hits += 1
    return hits / len(sample_a)

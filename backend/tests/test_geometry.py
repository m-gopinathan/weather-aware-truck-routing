"""Unit tests for core geometry, profile interpolation, and polyline helpers."""

import pytest

from core.geometry import (
    M_PER_MI,
    TRUCK_FACTOR,
    Profile,
    auto_interval,
    bearing,
    checkpoint_miles,
    haversine_mi,
    locate,
    miles_to_destination,
    offset_point,
    overlap_ratio,
    segment_bounds,
)
from core.polyline import merge_risk_segments, simplify, slice_polyline


def test_osrm_profile_midpoint_and_clamping() -> None:
    """Profile.from_osrm scales durations by TRUCK_FACTOR and locate() clamps ends."""
    coords = [[-90.0, 35.0], [-88.0, 35.0]]
    dist_m = [100.0 * M_PER_MI]
    dur_s = [3600.0]
    profile = Profile.from_osrm(coords, dist_m, dur_s)

    assert profile.total_mi == pytest.approx(100.0)
    assert profile.total_sec == pytest.approx(3600.0 * TRUCK_FACTOR)

    lng_mid, lat_mid, sec_mid = locate(profile, 50.0)
    assert lng_mid == pytest.approx(-89.0)
    assert lat_mid == pytest.approx(35.0)
    assert sec_mid == pytest.approx(1800.0 * TRUCK_FACTOR)

    assert locate(profile, -5.0) == (-90.0, 35.0, 0.0)
    assert locate(profile, 150.0) == (-88.0, 35.0, pytest.approx(3600.0 * TRUCK_FACTOR))


def test_ors_anchor_interpolation_proportional_to_haversine() -> None:
    """Profile.from_ors_anchors distributes step distance/duration by haversine length."""
    # Two sub-segments of equal latitude delta -> equal haversine distance.
    coords = [[-90.0, 35.0], [-89.0, 35.0], [-88.0, 35.0]]
    anchors = [(0, 2, 100.0 * M_PER_MI, 3600.0)]
    profile = Profile.from_ors_anchors(coords, anchors, truck_factor=1.0)

    assert profile.total_mi == pytest.approx(100.0)
    assert profile.total_sec == pytest.approx(3600.0)

    lng_mid, lat_mid, sec_mid = locate(profile, 50.0)
    assert lng_mid == pytest.approx(-89.0)
    assert lat_mid == pytest.approx(35.0)
    assert sec_mid == pytest.approx(1800.0)


def test_checkpoint_miles_exact_remainder_and_no_duplicates() -> None:
    """checkpoint_miles includes mile 0, step intervals, destination, and no duplicates."""
    assert checkpoint_miles(100.0, 25) == [0.0, 25.0, 50.0, 75.0, 100.0]
    assert checkpoint_miles(100.2, 25) == [0.0, 25.0, 50.0, 75.0, 100.2]
    assert checkpoint_miles(25.0, 25) == [0.0, 25.0]
    assert checkpoint_miles(25.2, 25) == [0.0, 25.2]
    assert checkpoint_miles(0.0, 10) == [0.0]


def test_miles_to_destination() -> None:
    """miles_to_destination returns remaining miles clamped at 0."""
    assert miles_to_destination(120.5, 20.5) == pytest.approx(100.0)
    assert miles_to_destination(120.5, 130.0) == 0.0


@pytest.mark.parametrize(
    ("total_mi", "expected"),
    [(50.0, 10), (149.9, 10), (150.0, 25), (500.0, 25), (500.1, 50)],
)
def test_auto_interval_thresholds(total_mi: float, expected: int) -> None:
    """auto_interval selects 10 (<150), 25 (150-500), or 50 (>500)."""
    assert auto_interval(total_mi) == expected


def test_segment_bounds_sum_to_total() -> None:
    """segment_bounds stretches partition [0, total_mi] with no gaps or overlaps."""
    miles = [0.0, 25.0, 50.0, 75.0, 100.0]
    bounds = segment_bounds(miles, total_mi=100.0)
    assert bounds == [
        (0.0, 12.5),
        (12.5, 37.5),
        (37.5, 62.5),
        (62.5, 87.5),
        (87.5, 100.0),
    ]
    assert sum(hi - lo for lo, hi in bounds) == pytest.approx(100.0)


def test_bearing_and_offset_point() -> None:
    """offset_point moves by the requested distance along the given bearing."""
    brng = bearing(-90.0, 35.0, -89.0, 35.0)
    assert brng == pytest.approx(89.7, abs=0.5)

    dest_lng, dest_lat = offset_point(-90.0, 35.0, 0.0, 20.0)
    assert haversine_mi(-90.0, 35.0, dest_lng, dest_lat) == pytest.approx(
        20.0, abs=0.05
    )
    assert dest_lat > 35.0


def test_overlap_ratio() -> None:
    """Identical routes have overlap 1.0; distant routes have overlap 0.0."""
    route_a = [[-90.0 + i * 0.01, 35.0] for i in range(40)]
    route_b = [[-90.0 + i * 0.01, 37.0] for i in range(40)]
    assert overlap_ratio(route_a, route_a) == pytest.approx(1.0)
    assert overlap_ratio(route_a, route_b) == pytest.approx(0.0)


def test_slice_polyline_and_merge_simplify() -> None:
    """slice_polyline extracts sub-path and merge_risk_segments merges + simplifies."""
    coords = [[-90.0, 35.0], [-89.5, 35.0], [-89.0, 35.0]]
    profile = Profile.from_osrm(
        coords, [50.0 * M_PER_MI, 50.0 * M_PER_MI], [1800, 1800]
    )

    sliced = slice_polyline(profile, 25.0, 75.0)
    assert sliced[0][0] == pytest.approx(-89.75)
    assert sliced[-1][0] == pytest.approx(-89.25)

    collinear = [[0.0, 0.0], [0.5, 0.0], [1.0, 0.0]]
    assert simplify(collinear, tolerance=0.0005) == [[0.0, 0.0], [1.0, 0.0]]

    merged = merge_risk_segments(
        [
            {"level": 1, "coords": [[0.0, 0.0], [0.5, 0.0]]},
            {"level": 1, "coords": [[0.5, 0.0], [1.0, 0.0]]},
            {"level": 2, "coords": [[1.0, 0.0], [1.5, 0.1]]},
        ]
    )
    assert len(merged) == 2
    assert merged[0] == {"level": 1, "coords": [[0.0, 0.0], [1.0, 0.0]]}
    assert merged[1] == {"level": 2, "coords": [[1.0, 0.0], [1.5, 0.1]]}

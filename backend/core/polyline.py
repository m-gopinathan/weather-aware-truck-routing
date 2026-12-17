"""Polyline slicing, simplification, and risk-segment merging."""

import math
from collections.abc import Sequence
from typing import Any

from core.geometry import Profile, locate

DEFAULT_SIMPLIFY_TOL_DEG = 0.0005


def slice_polyline(profile: Profile, lo_mi: float, hi_mi: float) -> list[list[float]]:
    """Extract polyline coordinates between lo_mi and hi_mi inclusive."""
    if hi_mi <= lo_mi or not profile.coords:
        lng, lat, _ = locate(profile, lo_mi)
        return [[lng, lat]]

    start_lng, start_lat, _ = locate(profile, lo_mi)
    end_lng, end_lat, _ = locate(profile, hi_mi)

    pts: list[list[float]] = [[start_lng, start_lat]]
    for coord, d in zip(profile.coords, profile.cum_mi):
        if lo_mi < d < hi_mi:
            pts.append([coord[0], coord[1]])
    if pts[-1] != [end_lng, end_lat]:
        pts.append([end_lng, end_lat])
    return pts


def _perp_distance(
    pt: Sequence[float], start: Sequence[float], end: Sequence[float]
) -> float:
    """Perpendicular distance from pt to segment (start, end) in coordinate space."""
    dx = end[0] - start[0]
    dy = end[1] - start[1]
    if dx == 0.0 and dy == 0.0:
        return math.hypot(pt[0] - start[0], pt[1] - start[1])
    num = abs(dy * pt[0] - dx * pt[1] + end[0] * start[1] - end[1] * start[0])
    return num / math.hypot(dx, dy)


def simplify(
    coords: Sequence[Sequence[float]], tolerance: float = DEFAULT_SIMPLIFY_TOL_DEG
) -> list[list[float]]:
    """Simplify a polyline using iterative Ramer-Douglas-Peucker."""
    n = len(coords)
    if n <= 2:
        return [[float(c[0]), float(c[1])] for c in coords]

    keep = [False] * n
    keep[0] = True
    keep[-1] = True
    stack: list[tuple[int, int]] = [(0, n - 1)]

    while stack:
        start, end = stack.pop()
        max_dist = 0.0
        max_idx = start
        for i in range(start + 1, end):
            dist = _perp_distance(coords[i], coords[start], coords[end])
            if dist > max_dist:
                max_dist = dist
                max_idx = i
        if max_dist > tolerance and max_idx != start:
            keep[max_idx] = True
            stack.append((start, max_idx))
            stack.append((max_idx, end))

    return [[float(coords[i][0]), float(coords[i][1])] for i in range(n) if keep[i]]


def merge_risk_segments(
    segments: Sequence[dict[str, Any]], tolerance: float = DEFAULT_SIMPLIFY_TOL_DEG
) -> list[dict[str, Any]]:
    """Merge adjacent risk segments sharing the same level and simplify geometry."""
    if not segments:
        return []

    merged: list[dict[str, Any]] = []
    for seg in segments:
        level = int(seg["level"])
        coords = [[float(c[0]), float(c[1])] for c in seg["coords"]]
        if merged and merged[-1]["level"] == level:
            prev_coords = merged[-1]["coords"]
            if prev_coords and coords and prev_coords[-1] == coords[0]:
                prev_coords.extend(coords[1:])
            else:
                prev_coords.extend(coords)
        else:
            merged.append({"level": level, "coords": coords})

    for seg in merged:
        seg["coords"] = simplify(seg["coords"], tolerance=tolerance)
    return merged

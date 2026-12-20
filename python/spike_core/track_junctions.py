# SPDX-License-Identifier: Apache-2.0
"""Mandatory centerline endpoint contacts; no width-overlap inference."""
from bisect import bisect_left, bisect_right
from collections import defaultdict
from math import hypot


def _xy(value):
    if isinstance(value, dict):
        return float(value.get("x", 0)), float(value.get("y", 0))
    return float(value[0]), float(value[1])


def track_endpoint_splits(tracks, selected_nets, tolerance_mm=1e-9):
    """Project same-net/layer endpoints onto segment interiors, in mm.

    The numerical coincidence tolerance is deliberately independent of mesh
    node snapping: increasing mesh tolerance must not create copper contact.
    A sorted endpoint index bounds candidate searches to each segment's x span.
    Collinear overlap endpoints are admitted; interior/interior crossings and
    finite-width contacts are outside this helper's scope.
    """
    groups = defaultdict(set)
    selected = set(selected_nets)
    for track in tracks:
        net = str(track.get("net_name") or track.get("net") or "")
        if net and (not selected or net in selected):
            key = (net, str(track.get("layer", "F.Cu")))
            groups[key].update(_xy(track[end]) for end in ("start", "end"))
    indexes = {key: sorted(points) for key, points in groups.items()}
    result = {}
    for index, track in enumerate(tracks):
        key = (str(track.get("net_name") or track.get("net") or ""), str(track.get("layer", "F.Cu")))
        points = indexes.get(key)
        if not points:
            continue
        ax, ay = _xy(track["start"])
        bx, by = _xy(track["end"])
        dx, dy = bx - ax, by - ay
        length = hypot(dx, dy)
        if length <= tolerance_mm:
            continue
        left = bisect_left(points, (min(ax, bx) - tolerance_mm, -float("inf")))
        right = bisect_right(points, (max(ax, bx) + tolerance_mm, float("inf")))
        splits = set()
        for px, py in points[left:right]:
            if not min(ay, by) - tolerance_mm <= py <= max(ay, by) + tolerance_mm:
                continue
            # Dot product gives distance along the segment; the 2D cross
            # product gives signed perpendicular distance after division by L.
            along = ((px - ax) * dx + (py - ay) * dy) / length
            normal = abs((px - ax) * dy - (py - ay) * dx) / length
            if tolerance_mm < along < length - tolerance_mm and normal <= tolerance_mm:
                splits.add(along / length)
        if splits:
            result[index] = sorted(splits)
    return result

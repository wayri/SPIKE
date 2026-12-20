# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 wayri
"""Exact connected-component aggregation for holed filled-zone cell fragments.

Groups vertical-sided convex trapezoid fragments returned by
`FilledCopperDomain.cell_fragments(x0, y0, x1, y1)` into connected copper
regions inside one grid cell without ever bridging across holes, slits, or
anti-pad cutouts. Preserves exact copper area (`sum(area(f))`), guarantees each
region center lies strictly inside physical copper, and exposes exact 1D cell
boundary intervals so inter-cell conductance evaluation runs in `O(B)` instead
of quadratic pairwise polygon scans.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
import math
from typing import Sequence

Point2D = tuple[float, float]
Interval = tuple[float, float]


@dataclass(frozen=True)
class CellCopperRegion:
    """One connected copper component inside a single grid cell."""

    area_mm2: float
    center: Point2D
    representative_polygon: list[Point2D]
    fragments: tuple[list[Point2D], ...]
    left_intervals: tuple[Interval, ...]
    right_intervals: tuple[Interval, ...]
    bottom_intervals: tuple[Interval, ...]
    top_intervals: tuple[Interval, ...]


def _poly_area(poly: Sequence[Point2D]) -> float:
    if len(poly) < 3:
        return 0.0
    total = 0.0
    n = len(poly)
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        total += x0 * y1 - x1 * y0
    return 0.5 * abs(total)


def _poly_centroid(poly: Sequence[Point2D]) -> Point2D:
    if len(poly) < 3:
        return poly[0]
    a2 = 0.0
    cx = 0.0
    cy = 0.0
    n = len(poly)
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        cr = x0 * y1 - x1 * y0
        a2 += cr
        cx += (x0 + x1) * cr
        cy += (y0 + y1) * cr
    if abs(a2) <= 1e-24:
        return (
            sum(p[0] for p in poly) / n,
            sum(p[1] for p in poly) / n,
        )
    return (cx / (3.0 * a2), cy / (3.0 * a2))


def _point_in_convex_poly(pt: Point2D, poly: Sequence[Point2D], tol: float = 1e-12) -> bool:
    px, py = pt
    sign = 0
    n = len(poly)
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        cr = (x1 - x0) * (py - y0) - (y1 - y0) * (px - x0)
        if abs(cr) <= tol * max(1.0, math.hypot(x1 - x0, y1 - y0)):
            continue
        cur = 1 if cr > 0.0 else -1
        if sign == 0:
            sign = cur
        elif cur != sign:
            return False
    return True


def _merge_intervals(intervals: list[Interval], tol: float = 1e-10) -> tuple[Interval, ...]:
    if not intervals:
        return ()
    intervals.sort()
    merged: list[list[float]] = [[intervals[0][0], intervals[0][1]]]
    for lo, hi in intervals[1:]:
        if hi <= lo:
            continue
        if lo <= merged[-1][1] + tol:
            if hi > merged[-1][1]:
                merged[-1][1] = hi
        else:
            merged.append([lo, hi])
    return tuple((a, b) for a, b in merged if b - a > 1e-12)


def interval_overlap_stats(
    first: Sequence[Interval], second: Sequence[Interval],
) -> tuple[float, float]:
    """Return `(total_overlap_length, weighted_overlap_midpoint)` in O(|first|+|second|)."""
    i = 0
    j = 0
    total = 0.0
    weighted = 0.0
    while i < len(first) and j < len(second):
        lo = first[i][0] if first[i][0] > second[j][0] else second[j][0]
        hi = first[i][1] if first[i][1] < second[j][1] else second[j][1]
        if hi > lo:
            span = hi - lo
            total += span
            weighted += span * 0.5 * (lo + hi)
        if first[i][1] <= second[j][1]:
            i += 1
        else:
            j += 1
    if total <= 0.0:
        return 0.0, 0.0
    return total, weighted / total


def build_cell_regions(
    fragments: Sequence[list[Point2D]],
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    *,
    edge_tol: float = 1e-10,
    min_shared_mm: float = 1e-9,
) -> list[CellCopperRegion]:
    """Group cell trapezoid fragments into exact connected copper components."""
    count = len(fragments)
    if count == 0:
        return []

    parent = list(range(count))

    def find(a: int) -> int:
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            if ra < rb:
                parent[rb] = ra
            else:
                parent[ra] = rb

    # Index vertical sides by exact coordinate bucket (cell_fragments preserves exact x coordinates).
    left_sides: dict[float, list[tuple[float, float, int]]] = defaultdict(list)
    right_sides: dict[float, list[tuple[float, float, int]]] = defaultdict(list)
    # Track exact 1D intervals on cell walls per fragment.
    frag_walls: list[tuple[list[Interval], list[Interval], list[Interval], list[Interval]]] = []

    for idx, poly in enumerate(fragments):
        l_int: list[Interval] = []
        r_int: list[Interval] = []
        b_int: list[Interval] = []
        t_int: list[Interval] = []
        n = len(poly)
        for i in range(n):
            ax, ay = poly[i]
            bx, by = poly[(i + 1) % n]
            if abs(ax - bx) <= edge_tol:
                y_lo, y_hi = (ay, by) if ay <= by else (by, ay)
                if y_hi - y_lo > min_shared_mm:
                    if abs(ax - x0) <= edge_tol:
                        l_int.append((y_lo, y_hi))
                    elif abs(ax - x1) <= edge_tol:
                        r_int.append((y_lo, y_hi))
                    # Classify vertical edges as left or right side of this trapezoid.
                    mid_x = sum(p[0] for p in poly) / n
                    target_map = left_sides if ax < mid_x else right_sides
                    target_map[ax].append((y_lo, y_hi, idx))
            elif abs(ay - by) <= edge_tol:
                x_lo, x_hi = (ax, bx) if ax <= bx else (bx, ax)
                if x_hi - x_lo > min_shared_mm:
                    if abs(ay - y0) <= edge_tol:
                        b_int.append((x_lo, x_hi))
                    elif abs(ay - y1) <= edge_tol:
                        t_int.append((x_lo, x_hi))
        frag_walls.append((l_int, r_int, b_int, t_int))

    # Connect adjacent trapezoids sharing a positive-length vertical segment via sweep.
    for x_coord, rights in right_sides.items():
        lefts = left_sides.get(x_coord)
        if not lefts:
            continue
        rights.sort()
        lefts.sort()
        j = 0
        for r_lo, r_hi, r_idx in rights:
            while j < len(lefts) and lefts[j][1] <= r_lo + min_shared_mm:
                j += 1
            k = j
            while k < len(lefts) and lefts[k][0] < r_hi - min_shared_mm:
                l_lo, l_hi, l_idx = lefts[k]
                if min(r_hi, l_hi) - max(r_lo, l_lo) > min_shared_mm:
                    union(r_idx, l_idx)
                k += 1

    groups: dict[int, list[int]] = defaultdict(list)
    for idx in range(count):
        groups[find(idx)].append(idx)

    regions: list[CellCopperRegion] = []
    for root in sorted(groups):
        members = groups[root]
        comp_polys = tuple(fragments[m] for m in members)
        areas = [_poly_area(p) for p in comp_polys]
        total_area = math.fsum(areas)
        largest_idx = max(range(len(members)), key=lambda k: areas[k])
        largest_poly = comp_polys[largest_idx]
        if len(comp_polys) == 1:
            center = _poly_centroid(largest_poly)
        else:
            centroids = [_poly_centroid(p) for p in comp_polys]
            wx = math.fsum(a * c[0] for a, c in zip(areas, centroids)) / max(total_area, 1e-30)
            wy = math.fsum(a * c[1] for a, c in zip(areas, centroids)) / max(total_area, 1e-30)
            candidate = (wx, wy)
            # Guarantee center stays strictly inside physical copper (never inside a hole!).
            center = candidate if any(_point_in_convex_poly(candidate, p) for p in comp_polys) else _poly_centroid(largest_poly)

        l_all: list[Interval] = []
        r_all: list[Interval] = []
        b_all: list[Interval] = []
        t_all: list[Interval] = []
        for m in members:
            li, ri, bi, ti = frag_walls[m]
            l_all.extend(li)
            r_all.extend(ri)
            b_all.extend(bi)
            t_all.extend(ti)
        regions.append(CellCopperRegion(
            area_mm2=total_area,
            center=center,
            representative_polygon=list(largest_poly),
            fragments=comp_polys,
            left_intervals=_merge_intervals(l_all),
            right_intervals=_merge_intervals(r_all),
            bottom_intervals=_merge_intervals(b_all),
            top_intervals=_merge_intervals(t_all),
        ))
    return regions


__all__ = [
    "CellCopperRegion",
    "build_cell_regions",
    "interval_overlap_stats",
]

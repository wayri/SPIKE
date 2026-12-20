# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 wayri
import math
import unittest

from python.spike_core.filled_cell_regions import (
    build_cell_regions,
    interval_overlap_stats,
)
from python.spike_core.filled_copper_path import prepare_filled_path


class FilledCellRegionsTests(unittest.TestCase):
    def test_circular_hole_merges_connected_slabs_and_conserves_area_with_interior_center(self):
        # 4x4 square with 24-gon circular cutout centered at (2, 2), radius 0.6.
        n = 24
        r = 0.6
        hole = [
            (round(2.0 + r * math.cos(-2 * math.pi * k / n), 6), round(2.0 + r * math.sin(-2 * math.pi * k / n), 6))
            for k in range(n)
        ]
        source = [(0.0, 0.0), (4.0, 0.0), (4.0, 4.0), (0.0, 4.0), (0.0, 0.0), *hole, hole[0], (0.0, 0.0)]
        domain = prepare_filled_path(source)
        frags = domain.cell_fragments(0.0, 0.0, 4.0, 4.0)
        self.assertGreater(len(frags), 10)
        regions = build_cell_regions(frags, 0.0, 0.0, 4.0, 4.0)
        self.assertEqual(len(regions), 1)
        reg = regions[0]
        hole_area = 0.5 * abs(sum(
            hole[i][0] * hole[(i + 1) % n][1] - hole[(i + 1) % n][0] * hole[i][1]
            for i in range(n)
        ))
        expected_area = 16.0 - hole_area
        self.assertAlmostEqual(reg.area_mm2, expected_area, places=12)
        # Center must lie strictly inside copper (NOT at (2, 2) inside the hole!).
        self.assertTrue(domain.contains(reg.center))
        self.assertEqual(reg.left_intervals, ((0.0, 4.0),))
        self.assertEqual(reg.right_intervals, ((0.0, 4.0),))
        self.assertEqual(reg.bottom_intervals, ((0.0, 4.0),))
        self.assertEqual(reg.top_intervals, ((0.0, 4.0),))

    def test_narrow_vertical_slit_keeps_two_disconnected_regions_separate(self):
        # Two disjoint strips inside [0, 4] x [0, 4] separated by a 0.02 mm slit.
        f_left = [(0.0, 0.0), (0.0, 4.0), (1.99, 4.0), (1.99, 0.0)]
        f_right = [(2.01, 0.0), (2.01, 4.0), (4.0, 4.0), (4.0, 0.0)]
        regions = build_cell_regions([f_left, f_right], 0.0, 0.0, 4.0, 4.0)
        self.assertEqual(len(regions), 2)
        self.assertAlmostEqual(sum(r.area_mm2 for r in regions), 4.0 * 3.98, places=12)

    def test_interval_overlap_stats(self):
        length, mid = interval_overlap_stats([(0.0, 1.0), (2.0, 4.0)], [(0.5, 3.0)])
        self.assertAlmostEqual(length, 1.5, places=12)
        # Weighted midpoint of [0.5, 1.0] (len 0.5, mid 0.75) and [2.0, 3.0] (len 1.0, mid 2.5)
        self.assertAlmostEqual(mid, (0.5 * 0.75 + 1.0 * 2.5) / 1.5, places=12)


if __name__ == "__main__":
    unittest.main()

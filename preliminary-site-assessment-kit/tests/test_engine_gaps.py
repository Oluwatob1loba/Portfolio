"""Tests for true edge-to-edge gap measurement."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import engine
from shapely.geometry import Polygon


class TestSideGapStats(unittest.TestCase):
    def test_slanted_boundary_gives_min_and_max(self):
        plot = Polygon([(0, 0), (10, 0), (10, -20), (0, -20)])
        # House touches the east edge; west edge is slightly turned so the
        # west gap varies from 1.0 to 2.0 m along its length.
        house = Polygon([(1, -5), (10, -5), (10, -15), (2, -15)])
        gaps = engine.side_gap_stats(plot, house)
        self.assertAlmostEqual(gaps["front"][0], 5.0, places=2)
        self.assertAlmostEqual(gaps["front"][1], 5.0, places=2)
        self.assertAlmostEqual(gaps["back"][0], 5.0, places=2)
        self.assertEqual(gaps["east"], (0.0, 0.0))
        self.assertAlmostEqual(gaps["west"][0], 1.0, places=2)
        self.assertGreater(gaps["west"][1], 1.9)

    def test_rectangular_house_inside_plot(self):
        plot = Polygon([(0, 0), (9.4, 0), (9.4, -18.4), (0, -18.4)])
        house = Polygon([(1.54, -5.8), (9.4, -5.8), (9.4, -17.16), (1.54, -17.16)])
        gaps = engine.side_gap_stats(plot, house)
        self.assertAlmostEqual(gaps["front"][0], 5.8, places=2)
        self.assertAlmostEqual(gaps["back"][0], 1.24, places=2)
        self.assertAlmostEqual(gaps["west"][0], 1.54, places=2)
        self.assertEqual(gaps["east"], (0.0, 0.0))

    def test_no_house_returns_empty(self):
        plot = Polygon([(0, 0), (10, 0), (10, -20), (0, -20)])
        self.assertEqual(engine.side_gap_stats(plot, None), {})


if __name__ == "__main__":
    unittest.main()

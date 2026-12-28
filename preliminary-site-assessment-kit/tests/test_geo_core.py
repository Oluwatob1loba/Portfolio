"""Synthetic validation tests for the geospatial diagnostics core.

Each test checks an algorithm against an analytic result or a known identity,
so the atlas numbers rest on verified procedures rather than visual inspection.
"""

import math
import os
import sys
import tempfile
import unittest

import numpy as np

ENGINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ENGINE not in sys.path:
    sys.path.insert(0, ENGINE)

import geo_core  # noqa: E402


class TestSolarPosition(unittest.TestCase):
    def test_equinox_noon_elevation(self):
        for lat in (6.5, 45.0, -33.9):
            elev, az = geo_core.solar_position(lat, 0.0, 80, 12.0, 0.0)
            # Near equinox the noon sun is close to 90 - |lat|; EoT shifts
            # true noon by a few minutes so allow 0.5 degrees.
            self.assertAlmostEqual(float(elev), 90.0 - abs(lat), delta=0.6)
            if lat > 0:
                self.assertTrue(150.0 < float(az) < 210.0)

    def test_solstice_noon_elevation(self):
        lat = 6.5
        elev_june, _ = geo_core.solar_position(lat, 0.0, 172, 12.0, 0.0)
        elev_dec, _ = geo_core.solar_position(lat, 0.0, 355, 12.0, 0.0)
        # declination +/- 23.44 deg; noon elevation = 90 - |lat - decl|
        self.assertAlmostEqual(float(elev_june), 90.0 - abs(lat - 23.44), delta=0.6)
        self.assertAlmostEqual(float(elev_dec), 90.0 - abs(lat + 23.44), delta=0.6)

    def test_morning_east_afternoon_west(self):
        _, az_morning = geo_core.solar_position(6.5, 0.0, 80, 9.0, 0.0)
        _, az_afternoon = geo_core.solar_position(6.5, 0.0, 80, 15.0, 0.0)
        self.assertTrue(60.0 < float(az_morning) < 120.0)
        self.assertTrue(240.0 < float(az_afternoon) < 300.0)

    def test_night_elevation_negative(self):
        elev, _ = geo_core.solar_position(6.5, 0.0, 80, 0.0, 0.0)
        self.assertLess(float(elev), 0.0)

    def test_shadow_length_analytic(self):
        self.assertAlmostEqual(float(geo_core.shadow_length(10.0, 45.0)), 10.0, places=6)
        self.assertAlmostEqual(
            float(geo_core.shadow_length(6.0, 30.0)), 6.0 * math.sqrt(3.0), places=6
        )


class TestTerrain(unittest.TestCase):
    def test_fill_sinks_removes_closed_pit(self):
        dem = np.full((5, 5), 10.0)
        dem[2, 2] = 5.0
        filled = geo_core.fill_sinks(dem)
        self.assertTrue(np.all(filled >= dem))
        self.assertGreater(filled[2, 2], 9.9)
        self.assertAlmostEqual(float(filled[0, 0]), 10.0)

    def test_d8_plane_slopes_south(self):
        # elevation falls by 1 m per cell toward the south (increasing row)
        dem = np.array([[100.0 - r for _ in range(5)] for r in range(6)])
        filled = geo_core.fill_sinks(dem)
        direction, accumulation = geo_core.d8_flow(filled, 1.0)
        # interior cells flow due south = index 4
        self.assertTrue(np.all(direction[1:5, 1:4] == 4))
        # accumulation grows downslope
        self.assertGreater(accumulation[5, 2], accumulation[0, 2])
        self.assertAlmostEqual(float(accumulation[5, 2]), 6.0, delta=0.01)

    def test_slope_and_aspect_on_tilted_plane(self):
        cellsize = 2.0
        dem = np.array([[r * 2.0 for _ in range(7)] for r in range(7)])
        deriv = geo_core.terrain_derivatives(dem, cellsize)
        # rise 2 m per 2 m cell -> 45 deg slope, downslope due north
        self.assertAlmostEqual(float(np.mean(deriv["slope_deg"][1:-1, 1:-1])), 45.0, delta=0.1)
        self.assertAlmostEqual(float(np.mean(deriv["aspect_deg"][1:-1, 1:-1])), 0.0, delta=0.1)

    def test_twi_higher_in_valley_than_ridge(self):
        # V-shaped valley along column 3, ridges at columns 0 and 6
        cols = np.arange(7)
        dem = np.tile(np.abs(cols - 3).astype(float), (7, 1))
        deriv = geo_core.terrain_derivatives(dem, 1.0)
        self.assertGreater(float(deriv["twi"][3, 3]), float(deriv["twi"][3, 0]))

    def test_clipped_dem_drains_and_has_finite_slope(self):
        # valid island surrounded by nodata, like a DEM clipped to a site mask
        dem = np.full((9, 9), np.nan)
        dem[2:7, 2:7] = np.array([[10.0 - 0.5 * r for _ in range(5)] for r in range(5)])
        deriv = geo_core.terrain_derivatives(dem, 1.0)
        valid = np.isfinite(dem)
        self.assertTrue(np.all(np.isfinite(deriv["filled"][valid])))
        self.assertTrue(np.all(np.isfinite(deriv["slope_deg"][valid])))
        self.assertTrue(np.all(np.isfinite(deriv["twi"][valid])))
        self.assertTrue(np.all(deriv["filled"][valid] >= dem[valid] - 1e-9))
        self.assertGreater(float(deriv["flow_accumulation"][valid].max()), 1.0)


class TestHorizonAndSky(unittest.TestCase):
    def test_flat_surface_svf_is_one(self):
        domain = geo_core.SurfaceDomain(0.0, 0.0, 60.0, 1.0)
        domain.finalise(6.0)
        horizon = geo_core.horizon_profiles(domain, [0.0], [0.0], 1.6, 72, 50.0)
        self.assertTrue(np.allclose(horizon, 0.0))
        svf = geo_core.sky_view_factor(horizon)
        self.assertAlmostEqual(float(svf[0]), 1.0, places=6)

    def test_wall_blocks_south_horizon(self):
        domain = geo_core.SurfaceDomain(0.0, 0.0, 60.0, 1.0)
        # wall block 10 m high spanning y in [-20, -18], x in [-10, 10]
        from shapely.geometry import box

        domain.building_mask = geo_core.rasterise_polygons(domain, [box(-10, -20, 10, -18)])
        domain.finalise(10.0)
        horizon = geo_core.horizon_profiles(domain, [0.0], [10.0], 1.6, 72, 50.0)
        # south bin is index 36 (centres at 182.5 deg)
        self.assertGreater(float(horizon[0, 36]), 15.0)
        # north bin index 0 is unobstructed
        self.assertAlmostEqual(float(horizon[0, 0]), 0.0, places=6)
        svf = geo_core.sky_view_factor(horizon)
        self.assertLess(float(svf[0]), 1.0)

    def test_relative_irradiation_flat_is_one(self):
        domain = geo_core.SurfaceDomain(0.0, 0.0, 60.0, 1.0)
        domain.finalise(6.0)
        horizon = geo_core.horizon_profiles(domain, [0.0], [0.0], 1.6, 72, 40.0)
        day, hour, elev, az = geo_core.annual_sun_positions(6.5, 3.4, 1.0, 1.0)
        hours, daylight, relative = geo_core.solar_exposure(horizon, az, elev, 72)
        self.assertAlmostEqual(float(relative[0]), 1.0, delta=1e-4)
        self.assertAlmostEqual(float(hours[0]), daylight, places=6)
        self.assertGreater(daylight, 4000.0)

    def test_wall_reduces_irradiation(self):
        from shapely.geometry import box

        domain = geo_core.SurfaceDomain(0.0, 0.0, 60.0, 1.0)
        domain.building_mask = geo_core.rasterise_polygons(domain, [box(-10, -20, 10, -18)])
        domain.finalise(10.0)
        horizon = geo_core.horizon_profiles(domain, [0.0], [-15.0], 1.6, 72, 50.0)
        day, hour, elev, az = geo_core.annual_sun_positions(6.5, 3.4, 1.0, 1.0)
        hours, daylight, relative = geo_core.solar_exposure(horizon, az, elev, 72)
        self.assertLess(float(relative[0]), 0.98)
        self.assertLess(float(hours[0]), daylight)


class TestViewshed(unittest.TestCase):
    def test_flat_open_ground_is_fully_visible(self):
        domain = geo_core.SurfaceDomain(0.0, 0.0, 40.0, 1.0)
        domain.finalise(6.0)
        frequency, stats = geo_core.viewshed_frequency(
            domain, [0.0], [0.0], eye_height_m=1.6, radius_m=30.0
        )
        self.assertGreater(stats["visible_area_fraction"], 0.98)
        self.assertGreater(stats["mean_visibility_frequency"], 0.98)

    def test_wall_reduces_visible_area(self):
        from shapely.geometry import box

        domain = geo_core.SurfaceDomain(0.0, 0.0, 40.0, 1.0)
        domain.building_mask = geo_core.rasterise_polygons(
            domain, [box(-15, 5, 15, 7)]
        )
        domain.finalise(12.0)
        frequency, stats = geo_core.viewshed_frequency(
            domain, [0.0], [0.0], eye_height_m=1.6, radius_m=30.0
        )
        self.assertLess(stats["visible_area_fraction"], 0.75)

    def test_viewshed_distance_and_building_fraction_are_bounded(self):
        from shapely.geometry import box

        domain = geo_core.SurfaceDomain(0.0, 0.0, 40.0, 1.0)
        domain.building_mask = geo_core.rasterise_polygons(
            domain, [box(-15, 5, 15, 7)]
        )
        domain.finalise(12.0)
        _, stats = geo_core.viewshed_frequency(
            domain, [-10.0, 10.0], [0.0, 0.0], eye_height_m=1.6, radius_m=30.0
        )
        self.assertGreater(stats["mean_visible_distance_m"], 0.0)
        self.assertLessEqual(stats["mean_visible_distance_m"], 30.0)
        self.assertGreaterEqual(stats["visible_building_fraction"], 0.0)
        self.assertLessEqual(stats["visible_building_fraction"], 1.0)


class TestMorphologyAndWind(unittest.TestCase):
    def test_orientation_and_spacing(self):
        from shapely.geometry import box

        # three long rectangles aligned north-south (orientation 90 deg)
        polys = [box(0, 0, 4, 12), box(10, 0, 14, 12), box(20, 0, 24, 12)]
        result = geo_core.building_morphology(polys, 100.0)
        self.assertTrue(result["available"])
        self.assertEqual(result["count"], 3)
        # long edge runs north-south -> angle 90 (mod 180)
        self.assertTrue(75.0 <= result["dominant_orientation_deg"] <= 105.0)
        self.assertAlmostEqual(result["median_nearest_neighbour_m"], 10.0, delta=0.5)

    def test_frontal_area_index_positive(self):
        from shapely.geometry import box

        polys = [box(0, 0, 10, 10)]
        fai = geo_core.frontal_area_index(polys, 6.0, 180.0, 1000.0)
        # width perpendicular to north-south approach is 10 m
        self.assertAlmostEqual(fai, 10.0 * 6.0 / 1000.0, places=6)

    def test_wind_statistics_constant_direction(self):
        rows = ["time,wind_speed_10m_kmh,wind_direction_10m_deg"]
        for day in range(1, 40):
            for hour in (0, 6, 12, 18):
                month = 1 if day < 20 else 7
                rows.append(f"2020-{month:02d}-{day % 28 + 1:02d}T{hour:02d}:00,10.0,225")
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "wind.csv")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("\n".join(rows))
            result = geo_core.wind_statistics(path)
        self.assertTrue(result["available"])
        self.assertAlmostEqual(result["prevailing_deg"], 225.0, delta=1.0)
        self.assertAlmostEqual(result["mean_kmh"], 10.0, delta=0.01)
        self.assertGreater(result["weibull_a"][10], 1.0)


class TestUncertainty(unittest.TestCase):
    def test_monte_carlo_is_deterministic_and_centred(self):
        boundary = np.array([[0, 0], [10, 0], [10, -20], [0, -20]], dtype=float)
        footprint = np.array([[2, -5], [8, -5], [8, -15], [2, -15]], dtype=float)
        first = geo_core.monte_carlo_geometry(boundary, footprint, 0.2, 300, 7)
        second = geo_core.monte_carlo_geometry(boundary, footprint, 0.2, 300, 7)
        self.assertEqual(first, second)
        self.assertAlmostEqual(first["metrics"]["plot_area_m2"]["mean"], 200.0, delta=3.0)
        self.assertLess(first["metrics"]["plot_area_m2"]["p05"], 200.0)
        self.assertGreater(first["metrics"]["plot_area_m2"]["p95"], 200.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)

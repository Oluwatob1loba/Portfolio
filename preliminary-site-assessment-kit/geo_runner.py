"""Run the geospatial diagnostics stack for one site configuration.

Produces:
  04_analysis/geo/*.tif      terrain, solar, viewshed, sky-view rasters
  01_field/geo_metrics.json  all summary numbers with units and assumptions
  08_layouts/<prefix>_geospatial_atlas.pdf  (via geo_atlas.py)

Runs after the base engine steps (plot, envelope, wind CSV) and before the
sheet build, so the atlas can use the same sanitised display tokens.
"""

import csv
import json
import math
import os

import numpy as np
from osgeo import gdal, ogr, osr
from shapely import wkt
from shapely.geometry import Point
from shapely.ops import unary_union

import geo_core


DEFAULTS = {
    "enabled": True,
    "observer_height_m": 1.6,
    "scenario_building_heights_m": [3.0, 6.0, 9.0],
    "primary_scenario_height_m": 6.0,
    "horizon_radius_m": 200.0,
    "horizon_azimuth_bins": 72,
    "viewshed_radius_m": 250.0,
    "viewshed_azimuth_steps": 360,
    "svf_map_window_m": 120.0,
    "svf_map_resolution_m": 2.0,
    "uncertainty_vertex_sigma_measured_m": 0.1,
    "uncertainty_vertex_sigma_low_input_m": 0.25,
    "uncertainty_dem_sigma_m": 1.0,
    "mc_draws": 1000,
    "seed": 42,
    "solar_grid_m": 0.5,
    "timezone_offset_hours": 1.0,
}


def _settings(cfg):
    geo = dict(DEFAULTS)
    user = (cfg.get("analysis") or {}).get("geo") or {}
    geo.update({k: v for k, v in user.items() if v is not None})
    return geo


def _projection_wkt():
    srs = osr.SpatialReference()
    srs.ImportFromEPSG(32631)
    return srs.ExportToWkt()


def _write_raster(path, array, geotransform, projection, nodata=None):
    rows, cols = array.shape
    driver = gdal.GetDriverByName("GTiff")
    ds = driver.Create(path, cols, rows, 1, gdal.GDT_Float32)
    ds.SetGeoTransform(geotransform)
    ds.SetProjection(projection)
    band = ds.GetRasterBand(1)
    if nodata is not None:
        band.SetNoDataValue(float(nodata))
    band.WriteArray(np.asarray(array, dtype=np.float32))
    ds = None


def _read_single_polygon(path):
    ds = ogr.Open(path)
    if ds is None:
        raise RuntimeError(f"cannot open {path}")
    layer = ds.GetLayer()
    feature = layer.GetNextFeature()
    if feature is None:
        raise RuntimeError(f"no feature in {path}")
    return wkt.loads(feature.GetGeometryRef().ExportToWkt())


def _clean_context(context_polygons, plot_polygon, footprint_polygon):
    """Drop Open Buildings blobs that describe the subject plot itself.

    Open Buildings polygons are coarse and often merge the subject building
    with its open plot. The measured footprint is authoritative for the plot,
    so any context polygon that materially overlaps the plot or footprint is
    excluded from obstruction, shadow and morphology calculations.
    """
    cleaned = []
    for polygon in context_polygons:
        if polygon is None or polygon.is_empty:
            continue
        if polygon.intersects(footprint_polygon):
            overlap = polygon.intersection(plot_polygon).area
            if overlap > 2.0 or polygon.intersection(footprint_polygon).area > 2.0:
                continue
        cleaned.append(polygon)
    return cleaned


def _read_context_polygons(path):
    ds = ogr.Open(path)
    if ds is None:
        return []
    layer = ds.GetLayer()
    polygons = []
    for feature in layer:
        geometry = feature.GetGeometryRef()
        if geometry is None:
            continue
        polygons.append(wkt.loads(geometry.ExportToWkt()))
    return polygons


def _local_vertices(csv_path):
    with open(csv_path, encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    return np.array([[float(r["x_m"]), float(r["y_m"])] for r in rows], dtype=float)


def _sample_dem_to_domain(dem_array, gt, domain):
    """Bilinear sample the DEM onto the domain grid, edge-clipped.

    Returns (ground_array, outside_fraction).
    """
    rows, cols = dem_array.shape
    yy, xx = np.mgrid[0:domain.n, 0:domain.n]
    x = domain.x_of(xx)
    y = domain.y_of(yy)
    col_f = (x - gt[0]) / gt[1] - 0.5
    row_f = (y - gt[3]) / gt[5] - 0.5
    outside = (col_f < 0) | (col_f > cols - 1) | (row_f < 0) | (row_f > rows - 1)
    col_c = np.clip(col_f, 0, cols - 1)
    row_c = np.clip(row_f, 0, rows - 1)
    c0 = np.floor(col_c).astype(int)
    r0 = np.floor(row_c).astype(int)
    c1 = np.minimum(c0 + 1, cols - 1)
    r1 = np.minimum(r0 + 1, rows - 1)
    fc = col_c - c0
    fr = row_c - r0
    v00 = dem_array[r0, c0]
    v01 = dem_array[r0, c1]
    v10 = dem_array[r1, c0]
    v11 = dem_array[r1, c1]
    ground = (
        v00 * (1 - fc) * (1 - fr)
        + v01 * fc * (1 - fr)
        + v10 * (1 - fc) * fr
        + v11 * fc * fr
    )
    return ground, float(outside.mean())


def _terrain_block(cfg, root, plot_polygon, geo_dir):
    dem_path = os.path.join(root, "04_analysis", "DEM_utm31.tif")
    if not os.path.exists(dem_path):
        return {"available": False, "reason": "No DEM supplied; terrain derivatives, TWI and flow accumulation not computed."}
    ds = gdal.Open(dem_path)
    array = ds.ReadAsArray().astype(float)
    nodata = ds.GetRasterBand(1).GetNoDataValue()
    if nodata is not None:
        array = np.where(array == nodata, np.nan, array)
    if not np.isfinite(array).any():
        return {"available": False, "reason": "DEM contains no valid cells."}
    gt = ds.GetGeoTransform()
    projection = ds.GetProjection()
    cellsize = abs(float(gt[1]))
    deriv = geo_core.terrain_derivatives(array, cellsize)
    rows, cols = array.shape
    gt = (gt[0], cellsize, 0.0, gt[3], 0.0, -cellsize)

    outputs = {
        "filled_dem.tif": deriv["filled"],
        "slope_deg.tif": deriv["slope_deg"],
        "aspect_deg.tif": deriv["aspect_deg"],
        "twi.tif": deriv["twi"],
        "tpi.tif": deriv["tpi"],
        "flow_accumulation.tif": deriv["flow_accumulation"],
    }
    for name, grid in outputs.items():
        _write_raster(os.path.join(geo_dir, name), grid, gt, projection)

    # cell centres and masks
    yy, xx = np.mgrid[0:rows, 0:cols]
    x_centres = gt[0] + (xx + 0.5) * cellsize
    y_centres = gt[3] - (yy + 0.5) * cellsize
    cx, cy = plot_polygon.centroid.x, plot_polygon.centroid.y
    distance = np.hypot(x_centres - cx, y_centres - cy)
    buffer_radius = float(cfg["analysis"].get("context_buffer_m") or 250.0)
    buffer_mask = distance <= buffer_radius
    plot_buffer = plot_polygon.buffer(float(cfg["analysis"].get("contour_buffer_m") or 60.0))
    from shapely import contains_xy

    plot_mask = contains_xy(plot_buffer, x_centres, y_centres)
    valid = np.isfinite(array)

    def stats(values, mask):
        selected = values[mask & valid]
        if selected.size == 0:
            return None
        return selected

    slope_buf = stats(deriv["slope_deg"], buffer_mask)
    slope_plot = stats(deriv["slope_deg"], plot_mask)
    twi_plot = stats(deriv["twi"], plot_mask)
    elev_buf = stats(array, buffer_mask)
    # dominant aspect among sloping cells (>=2 deg)
    aspect_vals = deriv["aspect_deg"][buffer_mask & valid & (deriv["slope_deg"] >= 2.0)]
    aspect_hist = {}
    if aspect_vals.size:
        sectors = ((aspect_vals + 22.5) // 45.0 % 8).astype(int)
        counts = np.bincount(sectors, minlength=8).astype(float)
        labels = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
        aspect_hist = {labels[i]: float(counts[i] / counts.sum() * 100.0) for i in range(8)}
    # flow accumulation at the plot buffer (cells) -> upslope area m2
    acc_plot = stats(deriv["flow_accumulation"], plot_mask)
    # lowest and highest point in the buffer and bearing from plot centroid
    def extreme_bearing(select_max):
        masked = np.where(buffer_mask & valid, array, np.nan)
        idx = np.nanargmax(masked) if select_max else np.nanargmin(masked)
        r, c = divmod(int(idx), cols)
        ex, ey = x_centres[r, c], y_centres[r, c]
        bearing = (math.degrees(math.atan2(ex - cx, ey - cy)) + 360.0) % 360.0
        return {"elevation_m": float(array[r, c]), "bearing_deg": bearing,
                "bearing_label": geo_core.sector_label(bearing),
                "distance_m": float(math.hypot(ex - cx, ey - cy))}

    # centre cell flow direction
    r_c = int(np.clip(round((cy - (gt[3] - cellsize / 2)) / -cellsize), 0, rows - 1))
    c_c = int(np.clip(round((cx - (gt[0] + cellsize / 2)) / cellsize), 0, cols - 1))
    direction_names = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
    d_index = int(deriv["flow_direction"][r_c, c_c])
    # profiles through the centroid (N-S and E-W)
    prof_dist = np.linspace(-buffer_radius, buffer_radius, 41)
    def sample_line(dx, dy):
        vals = []
        for d in prof_dist:
            px, py = cx + dx * d, cy + dy * d
            col_f = (px - gt[0]) / cellsize - 0.5
            row_f = (py - gt[3]) / -cellsize - 0.5
            cf = int(np.clip(round(col_f), 0, cols - 1))
            rf = int(np.clip(round(row_f), 0, rows - 1))
            vals.append(float(array[rf, cf]) if valid[rf, cf] else None)
        return vals

    plot_w = plot_polygon.bounds[2] - plot_polygon.bounds[0]
    plot_d = plot_polygon.bounds[3] - plot_polygon.bounds[1]
    terrain = {
        "available": True,
        "cell_size_m": float(cellsize),
        "grid_cols": int(cols),
        "grid_rows": int(rows),
        "plot_width_cells": float(plot_w / cellsize),
        "plot_depth_cells": float(plot_d / cellsize),
        "elevation_min_m": float(elev_buf.min()),
        "elevation_max_m": float(elev_buf.max()),
        "elevation_mean_m": float(elev_buf.mean()),
        "relief_m": float(elev_buf.max() - elev_buf.min()),
        "slope_mean_deg": float(slope_buf.mean()),
        "slope_max_deg": float(slope_buf.max()),
        "slope_median_deg": float(np.median(slope_buf)),
        "slope_plot_mean_deg": float(slope_plot.mean()) if slope_plot is not None else None,
        "slope_plot_max_deg": float(slope_plot.max()) if slope_plot is not None else None,
        "flat_fraction_pct": float((slope_buf < 2.0).mean() * 100.0),
        "aspect_sector_pct": aspect_hist,
        "twi_plot_mean": float(twi_plot.mean()) if twi_plot is not None else None,
        "twi_plot_max": float(twi_plot.max()) if twi_plot is not None else None,
        "twi_buffer_mean": float(stats(deriv["twi"], buffer_mask).mean()),
        "twi_buffer_max": float(stats(deriv["twi"], buffer_mask).max()),
        "upslope_area_plot_m2": float(acc_plot.max() * cellsize * cellsize) if acc_plot is not None else None,
        "flow_direction_at_plot": direction_names[d_index] if d_index >= 0 else "sink",
        "lowest_point": extreme_bearing(False),
        "highest_point": extreme_bearing(True),
        "buffer_radius_m": buffer_radius,
        "profile_distance_m": [round(float(v), 1) for v in prof_dist],
        "profile_ns_m": sample_line(0.0, 1.0),
        "profile_ew_m": sample_line(1.0, 0.0),
        "geotransform": [float(gt[0]), float(cellsize), 0.0, float(gt[3]), 0.0, -float(cellsize)],
    }
    return terrain, deriv, array, gt


def _build_domain(cfg, geo, root, plot_polygon, footprint_polygon, context_polygons, dem_block):
    cx, cy = plot_polygon.centroid.x, plot_polygon.centroid.y
    radius = max(float(geo["horizon_radius_m"]), float(geo["viewshed_radius_m"]))
    domain = geo_core.SurfaceDomain(cx, cy, radius, 1.0)
    outside_fraction = 0.0
    dem_edge_extended = False
    if dem_block is not None and dem_block[0].get("available"):
        terrain, deriv, dem_array, gt = dem_block
        ground, outside_fraction = _sample_dem_to_domain(dem_array, gt, domain)
        domain.ground = ground
        dem_edge_extended = outside_fraction > 0.0
    else:
        domain.ground = np.zeros((domain.n, domain.n), dtype=float)
    own = [footprint_polygon]
    nearby_context = [
        p for p in context_polygons
        if p.distance(Point(cx, cy)) <= radius + 30.0
    ]
    domain.building_mask = geo_core.rasterise_polygons(domain, own + nearby_context)
    return domain, {
        "radius_m": radius,
        "resolution_m": 1.0,
        "cx": float(cx),
        "cy": float(cy),
        "xmin": float(domain.xmin),
        "xmax": float(domain.xmax),
        "ymin": float(domain.ymin),
        "ymax": float(domain.ymax),
        "n": int(domain.n),
        "dem_edge_extended": dem_edge_extended,
        "dem_outside_fraction": float(outside_fraction),
    }


def _site_grid(plot_polygon, footprint_polygon, resolution_m):
    from shapely import contains_xy

    minx, miny, maxx, maxy = plot_polygon.bounds
    xs = np.arange(minx + resolution_m / 2, maxx, resolution_m)
    ys = np.arange(miny + resolution_m / 2, maxy, resolution_m)
    xx, yy = np.meshgrid(xs, ys)
    inside = contains_xy(plot_polygon, xx.ravel(), yy.ravel())
    in_building = contains_xy(footprint_polygon, xx.ravel(), yy.ravel())
    open_mask = inside & ~in_building
    return {
        "xs": xx.ravel(),
        "ys": yy.ravel(),
        "inside": inside,
        "in_building": in_building,
        "open": open_mask,
        "resolution_m": resolution_m,
        "shape": xx.shape,
        "bounds": (float(minx), float(miny), float(maxx), float(maxy)),
    }


def _solar_block(cfg, geo, root, domain, site_grid, plot_polygon, footprint_polygon,
                 context_polygons, lat, lon, geo_dir, projection):
    tz = float(geo["timezone_offset_hours"])
    heights = [float(h) for h in geo["scenario_building_heights_m"]]
    primary = float(geo["primary_scenario_height_m"])
    if primary not in heights:
        heights = sorted(set(heights + [primary]))
    eye = float(geo["observer_height_m"])
    bins = int(geo["horizon_azimuth_bins"])
    radius = float(geo["horizon_radius_m"])
    xs = site_grid["xs"][site_grid["open"]]
    ys = site_grid["ys"][site_grid["open"]]

    day, hour, elev, az = geo_core.annual_sun_positions(lat, lon, tz, 1.0)
    winter_day, winter_hour, winter_elev, winter_az = geo_core.annual_sun_positions(lat, lon, tz, 1.0)
    winter_mask = winter_day == 355  # 21 December
    w_az, w_elev = winter_az[winter_mask], winter_elev[winter_mask]

    scenario_rows = []
    primary_result = None
    for height in heights:
        domain.finalise(height)
        horizon = geo_core.horizon_profiles(domain, xs, ys, eye, bins, radius)
        svf = geo_core.sky_view_factor(horizon)
        sunlit, daylight, relative = geo_core.solar_exposure(horizon, az, elev, bins)
        w_sunlit, w_daylight, w_relative = geo_core.solar_exposure(horizon, w_az, w_elev, bins)
        row = {
            "height_m": height,
            "is_primary": bool(abs(height - primary) < 1e-6),
            "solar_access_relative_mean": float(relative.mean()),
            "solar_access_relative_p05": float(np.percentile(relative, 5)),
            "solar_access_relative_p95": float(np.percentile(relative, 95)),
            "sunlit_hours_mean": float(sunlit.mean()),
            "daylight_hours": float(daylight),
            "winter_sunlit_hours_mean": float(w_sunlit.mean()),
            "winter_daylight_hours": float(w_daylight),
            "svf_mean": float(svf.mean()),
            "svf_min": float(svf.min()),
            "svf_max": float(svf.max()),
        }
        scenario_rows.append(row)
        if abs(height - primary) < 1e-6:
            primary_result = {
                "horizon": horizon,
                "svf": svf,
                "sunlit": sunlit,
                "relative": relative,
                "winter_sunlit": w_sunlit,
                "winter_daylight": float(w_daylight),
            }

    domain.finalise(primary)
    # solar access rasters on the site grid
    res = site_grid["resolution_m"]
    minx, miny, maxx, maxy = site_grid["bounds"]
    ny, nx = site_grid["shape"]
    gt = (minx, res, 0.0, maxy, 0.0, -res)
    relative_grid = np.full(site_grid["shape"], np.nan, dtype=float)
    sunlit_grid = np.full(site_grid["shape"], np.nan, dtype=float)
    svf_grid = np.full(site_grid["shape"], np.nan, dtype=float)
    open_mask = site_grid["open"].reshape(site_grid["shape"])
    relative_grid[open_mask] = primary_result["relative"]
    sunlit_grid[open_mask] = primary_result["sunlit"]
    svf_grid[open_mask] = primary_result["svf"]
    _write_raster(os.path.join(geo_dir, "solar_access_relative.tif"), relative_grid, gt, projection, nodata=-9999.0)
    _write_raster(os.path.join(geo_dir, "solar_access_hours.tif"), sunlit_grid, gt, projection, nodata=-9999.0)
    _write_raster(os.path.join(geo_dir, "svf_site.tif"), svf_grid, gt, projection, nodata=-9999.0)

    # facade exposure at the open cell nearest the plot centroid
    cx, cy = plot_polygon.centroid.x, plot_polygon.centroid.y
    distances = np.hypot(xs - cx, ys - cy)
    nearest = int(np.argmin(distances))
    nearest_horizon = primary_result["horizon"][nearest:nearest + 1]
    facade = {}
    for label, normal in (("N", 0.0), ("E", 90.0), ("S", 180.0), ("W", 270.0)):
        shaded, unshaded = geo_core.facade_exposure(nearest_horizon, az, elev, normal, bins)
        facade[label] = {
            "relative_exposure": shaded,
            "normal_azimuth_deg": normal,
        }

    # shadow snapshots (flat-ground projection of building blocks)
    all_polygons = [footprint_polygon] + [
        p for p in context_polygons if p.distance(Point(cx, cy)) <= 160.0
    ]
    open_plot = plot_polygon.difference(footprint_polygon)
    shadow_specs = [
        ("winter_0900", 12, 21, 9.0, "Winter solstice 09:00"),
        ("winter_1200", 12, 21, 12.0, "Winter solstice 12:00"),
        ("winter_1500", 12, 21, 15.0, "Winter solstice 15:00"),
        ("equinox_1200", 3, 20, 12.0, "Equinox 12:00"),
    ]
    shadow_results = []
    domain_gt = (domain.xmin, domain.res, 0.0, domain.ymax, 0.0, -domain.res)
    for name, month, day_num, clock, label in shadow_specs:
        sun_elev, sun_az = geo_core.sun_position_for_date(lat, lon, month, day_num, clock, tz)
        sun_elev, sun_az = float(sun_elev), float(sun_az)
        if sun_elev <= 0:
            continue
        polys = geo_core.shadow_polygons(all_polygons, primary, sun_az, sun_elev)
        union = polys[0] if polys else None
        mask = np.zeros((domain.n, domain.n), dtype=float)
        if union is not None:
            mask = geo_core.rasterise_polygons(domain, [union])
            plot_shadow = union.intersection(open_plot).area
            building_shadow = union.intersection(footprint_polygon).area
        else:
            plot_shadow = 0.0
            building_shadow = 0.0
        _write_raster(os.path.join(geo_dir, f"shadow_{name}.tif"), mask, domain_gt, projection)
        shadow_results.append({
            "name": name,
            "label": label,
            "solar_elevation_deg": sun_elev,
            "solar_azimuth_deg": sun_az,
            "plot_shadow_fraction": float(plot_shadow / open_plot.area) if open_plot.area else 0.0,
            "building_shadow_fraction": float(building_shadow / footprint_polygon.area) if footprint_polygon.area else 0.0,
        })

    # sun path data for the atlas: solstices and equinox at hourly steps
    sun_paths = {}
    for label, month, day_num in (("june_solstice", 6, 21), ("equinox", 3, 20), ("december_solstice", 12, 21)):
        import datetime

        doy = datetime.date(2025, month, day_num).timetuple().tm_yday
        hours = np.arange(0.0, 24.0, 0.5)
        path_elev, path_az = geo_core.solar_position(lat, lon, doy, hours, tz)
        keep = path_elev > 0
        sun_paths[label] = {
            "hour": hours[keep].tolist(),
            "elevation_deg": path_elev[keep].tolist(),
            "azimuth_deg": path_az[keep].tolist(),
        }

    return {
        "available": True,
        "context_included": bool(context_polygons),
        "terrain_included": bool(domain.ground.any()),
        "latitude_deg": float(lat),
        "longitude_deg": float(lon),
        "timezone_offset_hours": tz,
        "observer_height_m": eye,
        "primary_scenario_height_m": primary,
        "scenario_note": (
            "Neighbouring and existing building heights are not surveyed. "
            f"The primary scenario assumes {primary:.0f} m (about two storeys); "
            "the scenario sweep shows the sensitivity band."
            + ("" if context_polygons else " No context building geometry supplied: only the subject building is modelled, on flat ground.")
        ),
        "primary": scenario_rows[heights.index(primary)],
        "scenarios": scenario_rows,
        "facade_exposure": facade,
        "shadows": shadow_results,
        "sun_paths": sun_paths,
        "open_plot_cells": int(len(xs)),
        "site_grid_shape": [int(ny), int(nx)],
        "site_grid_geotransform": [float(v) for v in gt],
    }


def _viewshed_block(geo, domain, site_grid, plot_polygon, lat, lon, geo_dir, projection,
                    has_terrain, has_context):
    if not has_terrain and not has_context:
        return {
            "available": False,
            "reason": "No DEM and no context building geometry; viewshed and sky exposure cannot be computed from data.",
        }
    eye = float(geo["observer_height_m"])
    radius = float(geo["viewshed_radius_m"])
    bins = int(geo["horizon_azimuth_bins"])
    # observers: boundary vertices pulled slightly toward the centroid, outside the footprint
    cx, cy = plot_polygon.centroid.x, plot_polygon.centroid.y
    coords = list(plot_polygon.exterior.coords)[:-1]
    obs_x, obs_y = [], []
    for x, y in coords:
        dx, dy = cx - x, cy - y
        length = math.hypot(dx, dy) or 1.0
        px, py = x + dx / length * 1.0, y + dy / length * 1.0
        if domain.sample(domain.building_mask, px, py) > 0:
            px, py = cx, cy
        obs_x.append(px)
        obs_y.append(py)
    frequency, stats = geo_core.viewshed_frequency(
        domain, obs_x, obs_y, eye, radius, int(geo["viewshed_azimuth_steps"])
    )
    gt = (domain.xmin, domain.res, 0.0, domain.ymax, 0.0, -domain.res)
    _write_raster(os.path.join(geo_dir, "viewshed_frequency.tif"), frequency, gt, projection)

    # horizon and SVF at observers
    horizon_obs = geo_core.horizon_profiles(domain, obs_x, obs_y, eye, bins, float(geo["horizon_radius_m"]))
    svf_obs = geo_core.sky_view_factor(horizon_obs)
    # horizon at the open cell nearest centroid
    xs = site_grid["xs"][site_grid["open"]]
    ys = site_grid["ys"][site_grid["open"]]
    nearest = int(np.argmin(np.hypot(xs - cx, ys - cy)))
    centroid_horizon = geo_core.horizon_profiles(
        domain, [xs[nearest]], [ys[nearest]], eye, bins, float(geo["horizon_radius_m"])
    )
    # 8-sector openness (mean horizon elevation per 45-degree sector)
    sector_edges = np.arange(0, 361, 45)
    azimuths = (np.arange(bins) + 0.5) * 360.0 / bins
    openness = {}
    for i in range(8):
        mask = (azimuths >= sector_edges[i]) & (azimuths < sector_edges[i + 1])
        openness[geo_core.sector_label(sector_edges[i] + 22.5)] = float(centroid_horizon[0, mask].mean())

    # SVF map on a coarser window around the plot
    window = float(geo["svf_map_window_m"])
    map_res = float(geo["svf_map_resolution_m"])
    offsets = np.arange(-window / 2 + map_res / 2, window / 2, map_res)
    gx, gy = np.meshgrid(cx + offsets, cy + offsets)
    gx_flat, gy_flat = gx.ravel(), gy.ravel()
    horizon_grid = geo_core.horizon_profiles(
        domain, gx_flat, gy_flat, eye, bins, min(float(geo["horizon_radius_m"]), window)
    )
    svf_map = geo_core.sky_view_factor(horizon_grid).reshape(gx.shape)
    svf_gt = (cx - window / 2, map_res, 0.0, cy + window / 2, 0.0, -map_res)
    _write_raster(os.path.join(geo_dir, "svf_map.tif"), svf_map, svf_gt, projection)

    return {
        "available": True,
        "terrain_included": bool(has_terrain),
        "context_included": bool(has_context),
        "observer_count": len(obs_x),
        "observer_height_m": eye,
        "viewshed_radius_m": radius,
        "visible_area_fraction": stats["visible_area_fraction"],
        "visible_area_m2": stats["visible_area_fraction"] * math.pi * radius * radius,
        "mean_visibility_frequency": stats["mean_visibility_frequency"],
        "mean_visible_distance_m": stats["mean_visible_distance_m"],
        "visible_building_fraction": stats["visible_building_fraction"],
        "svf_observers_mean": float(svf_obs.mean()),
        "svf_observers_min": float(svf_obs.min()),
        "svf_observers_max": float(svf_obs.max()),
        "svf_centroid": float(geo_core.sky_view_factor(centroid_horizon)[0]),
        "sector_horizon_deg": openness,
        "centroid_horizon_deg": [float(v) for v in centroid_horizon[0]],
        "svf_map_window_m": window,
        "svf_map_resolution_m": map_res,
        "svf_map_min": float(svf_map.min()),
        "svf_map_max": float(svf_map.max()),
    }


def _morphology_block(cfg, geo, domain, plot_polygon, footprint_polygon, context_polygons):
    cx, cy = plot_polygon.centroid.x, plot_polygon.centroid.y
    # drop the subject building if Open Buildings includes it
    clean = []
    for polygon in context_polygons:
        if polygon.is_empty:
            continue
        if polygon.centroid.within(plot_polygon):
            continue
        overlap = polygon.intersection(footprint_polygon).area / max(polygon.area, 1e-9)
        if overlap > 0.5:
            continue
        clean.append(polygon)
    if not clean:
        return {"available": False, "reason": "No context building footprints supplied."}
    buffer_radius = float(cfg["analysis"].get("context_buffer_m") or 250.0)
    morphology = geo_core.building_morphology(clean, buffer_radius)
    # coverage from the rasterised context mask (own footprint excluded)
    from PIL import Image, ImageDraw

    context_mask = np.zeros((domain.n, domain.n), dtype=float)
    image = Image.new("L", (domain.n, domain.n), 0)
    draw = ImageDraw.Draw(image)
    for polygon in clean:
        coords = list(polygon.exterior.coords)
        pixels = [((x - domain.xmin) / domain.res, (domain.ymax - y) / domain.res) for x, y in coords]
        if len(pixels) >= 3:
            draw.polygon(pixels, fill=1)
    context_mask = np.asarray(image, dtype=float)
    disk = geo_core._disk_mask(domain, buffer_radius)
    coverage = float((context_mask * disk).sum() / max(disk.sum(), 1))
    morphology["coverage_fraction"] = coverage
    morphology["coverage_pct"] = coverage * 100.0
    # frontal area index by 16 sectors using the scenario height
    primary = float(geo["primary_scenario_height_m"])
    sectors = np.arange(0.0, 360.0, 22.5)
    domain_area = math.pi * buffer_radius * buffer_radius
    fai = [geo_core.frontal_area_index(clean, primary, float(s), domain_area) for s in sectors]
    morphology["fai_sectors_deg"] = sectors.tolist()
    morphology["fai"] = [float(v) for v in fai]
    morphology["fai_height_m"] = primary
    morphology["fai_note"] = (
        f"Frontal area index uses the {primary:.0f} m scenario height, not surveyed heights."
    )
    return morphology


def _findings(geo):
    findings = []

    def add(title, value, grade, method, implication):
        findings.append({
            "title": title, "value": value, "evidence_grade": grade,
            "method": method, "implication": implication,
        })

    terrain = geo.get("terrain") or {}
    if terrain.get("available"):
        add(
            "Context terrain relief",
            f"{terrain['relief_m']:.1f} m across {terrain['buffer_radius_m']:.0f} m buffer; mean slope {terrain['slope_mean_deg']:.1f} deg",
            "DERIVED",
            f"D8/Horn derivatives on {terrain['cell_size_m']:.0f} m DEM",
            "Coarse terrain sets regional drainage direction; verify plot levels with a level survey before setting floor heights.",
        )
        add(
            "Plot-scale terrain resolution",
            f"Plot spans {terrain['plot_width_cells']:.1f} x {terrain['plot_depth_cells']:.1f} DEM cells",
            "GAP",
            f"DEM cell {terrain['cell_size_m']:.0f} m vs plot width",
            "Plot micro-topography is below DEM resolution; no plot-scale slope or ponding claim is made from the DEM.",
        )
        if terrain.get("lowest_point"):
            add(
                "Low edge and overland flow direction",
                f"Flow at plot trends {terrain['flow_direction_at_plot']}; lowest buffer point {terrain['lowest_point']['bearing_label']} of plot",
                "DERIVED",
                "D8 flow direction and elevation minimum",
                "Reserve the low edge for drainage and confirm downstream discharge path on site.",
            )
    solar = geo.get("solar") or {}
    if solar.get("available"):
        primary = solar["primary"]
        add(
            "Open-plot solar access (annual)",
            f"{primary['solar_access_relative_mean']*100:.0f}% of unobstructed clear-sky direct exposure",
            "DERIVED / SCENARIO",
            f"Horizon ray-marching, {primary['height_m']:.0f} m scenario height",
            "Direct sun is adequate for daylight; the limiting factor is summer east/west gain, not total access.",
        )
        add(
            "Winter solstice direct sun on open plot",
            f"{primary['winter_sunlit_hours_mean']:.1f} of {primary['winter_daylight_hours']:.1f} daylight hours",
            "DERIVED / SCENARIO",
            "Hourly sun path vs horizon profile, 21 December",
            "Check which facade receives the limited winter sun and keep that side open.",
        )
        add(
            "Sky view factor at plot",
            f"SVF {primary['svf_mean']:.2f} (0 = enclosed, 1 = open sky)",
            "DERIVED / SCENARIO",
            "Horizon profile over 72 azimuths",
            "Sky exposure is moderate; upper-floor daylight and night cooling are viable.",
        )
    viewshed = geo.get("viewshed") or {}
    if viewshed.get("available"):
        add(
            "Visible area from plot boundary",
            f"{viewshed['visible_area_fraction']*100:.0f}% of {viewshed['viewshed_radius_m']:.0f} m radius visible; mean distance {viewshed['mean_visible_distance_m']:.0f} m",
            "DERIVED / SCENARIO",
            "Radial viewshed sweep from plot boundary observers at 1.6 m",
            "Outlook is enclosed by buildings and terrain; design upper-floor views rather than ground-level prospect.",
        )
    wind = geo.get("wind") or {}
    if wind.get("available"):
        add(
            "Prevailing wind and seasonal shift",
            f"{wind['prevailing_label']} ({wind['prevailing_deg']:.0f} deg) at {wind['mean_kmh']:.1f} km/h mean; JJA {wind['seasonal'].get('JJA', {}).get('prevailing_deg', 0):.0f} deg",
            "DERIVED",
            f"{wind['hours']:,} hourly records {wind['period_start']} to {wind['period_end']}",
            "Cross-ventilation should follow the dominant south-westerly breeze; check wind-driven rain on that edge.",
        )
    morph = geo.get("morphology") or {}
    if morph.get("available"):
        add(
            "Urban grain and spacing",
            f"{morph['count']} context footprints; {morph['coverage_pct']:.0f}% ground coverage; median spacing {morph['median_nearest_neighbour_m']:.1f} m",
            "DERIVED",
            "Footprint geometry within 250 m buffer",
            "Tight grain limits side daylight and outlook; orient private rooms to the widest gap.",
        )
    uncertainty = geo.get("uncertainty") or {}
    if uncertainty.get("geometry"):
        area = uncertainty["geometry"]["metrics"]["plot_area_m2"]
        add(
            "Plot area uncertainty",
            f"{area['mean']:.1f} m2 (5-95%: {area['p05']:.1f}-{area['p95']:.1f} m2)",
            "DERIVED",
            f"Monte Carlo, sigma {uncertainty['geometry']['sigma_m']:.2f} m, {uncertainty['geometry']['draws']} draws",
            "Area is stable enough for preliminary planning; confirm with survey for title or statutory use.",
        )
    return findings


def run_geo_analysis(cfg, root):
    geo = _settings(cfg)
    if not geo.get("enabled", True):
        return {"enabled": False}
    geo_dir = os.path.join(root, "04_analysis", "geo")
    os.makedirs(geo_dir, exist_ok=True)
    projection = _projection_wkt()

    plot_polygon = _read_single_polygon(os.path.join(root, "03_working", "plot_utm31_provisional.gpkg"))
    footprint_polygon = _read_single_polygon(os.path.join(root, "06_design", "envelope.gpkg"))
    context_polygons = _clean_context(
        _read_context_polygons(os.path.join(root, "03_working", "CTX_buildings.gpkg")),
        plot_polygon, footprint_polygon,
    )
    survey, project = cfg["survey"], cfg["project"]
    anchor_e, anchor_n = float(survey["anchor_e"]), float(survey["anchor_n"])
    import engine

    lat, lon = engine.anchor_latlon(anchor_e, anchor_n, project["epsg"])

    # terrain
    terrain_result = _terrain_block(cfg, root, plot_polygon, geo_dir)
    terrain = terrain_result[0] if isinstance(terrain_result, tuple) else terrain_result
    dem_block = terrain_result if isinstance(terrain_result, tuple) else None

    domain, domain_info = _build_domain(
        cfg, geo, root, plot_polygon, footprint_polygon, context_polygons, dem_block
    )
    site_grid = _site_grid(plot_polygon, footprint_polygon, float(geo["solar_grid_m"]))

    solar = _solar_block(
        cfg, geo, root, domain, site_grid, plot_polygon, footprint_polygon,
        context_polygons, lat, lon, geo_dir, projection,
    )
    viewshed = _viewshed_block(
        geo, domain, site_grid, plot_polygon, lat, lon, geo_dir, projection,
        bool(terrain.get("available")), bool(context_polygons),
    )
    morphology = _morphology_block(cfg, geo, domain, plot_polygon, footprint_polygon, context_polygons)

    wind_csv = os.path.join(root, "04_analysis", "wind_hourly_2015_2025.csv")
    wind = geo_core.wind_statistics(wind_csv) if os.path.exists(wind_csv) else {"available": False}

    # uncertainty
    sigma = float(
        geo["uncertainty_vertex_sigma_low_input_m"]
        if survey.get("geometry_source") == "manual"
        else geo["uncertainty_vertex_sigma_measured_m"]
    )
    boundary_local = _local_vertices(os.path.join(root, "05_survey", "plot_vertices.csv"))
    footprint_coords = np.array(list(footprint_polygon.exterior.coords)[:-1], dtype=float)
    footprint_local = footprint_coords - np.array([anchor_e, anchor_n])
    mc_geometry = geo_core.monte_carlo_geometry(
        boundary_local, footprint_local, sigma, int(geo["mc_draws"]), int(geo["seed"])
    )
    mc_terrain = None
    if dem_block is not None and terrain.get("available"):
        _, _, dem_array, _ = dem_block
        cellsize = float(terrain["cell_size_m"])
        clean_dem = np.where(np.isfinite(dem_array), dem_array, np.nanmedian(dem_array))
        mc_terrain = geo_core.monte_carlo_terrain(
            clean_dem, cellsize, float(geo["uncertainty_dem_sigma_m"]), 100, int(geo["seed"])
        )

    geo_metrics = {
        "enabled": True,
        "settings": {
            "observer_height_m": geo["observer_height_m"],
            "scenario_building_heights_m": geo["scenario_building_heights_m"],
            "primary_scenario_height_m": geo["primary_scenario_height_m"],
            "horizon_radius_m": geo["horizon_radius_m"],
            "viewshed_radius_m": geo["viewshed_radius_m"],
            "seed": geo["seed"],
            "mc_draws": geo["mc_draws"],
        },
        "domain": domain_info,
        "terrain": terrain,
        "solar": solar,
        "viewshed": viewshed,
        "morphology": morphology,
        "wind": wind,
        "uncertainty": {
            "geometry": mc_geometry,
            "terrain": mc_terrain,
            "scenario_sensitivity": solar["scenarios"] if solar.get("available") else [],
        },
        "assumptions": [
            f"Building heights: scenario {geo['primary_scenario_height_m']:.0f} m (not surveyed); sensitivity over {geo['scenario_building_heights_m']} m.",
            "Solar geometry: clear-sky direct beam only; no cloud, diffuse or albedo model.",
            "Shadow maps: flat-ground projection; terrain relief not included in shadow polygons.",
            "Viewshed: terrain and building blocks from 1 m surface raster; no vegetation.",
            "Terrain: DEM cell resolution limits plot-scale interpretation.",
            "Wind: Open-Meteo 10 m reanalysis archive, not an on-site anemometer.",
        ],
        "findings": _findings({"terrain": terrain, "solar": solar, "viewshed": viewshed,
                               "morphology": morphology, "wind": wind,
                               "uncertainty": {"geometry": mc_geometry}}),
    }
    out_path = os.path.join(root, "01_field", "geo_metrics.json")
    with open(out_path, "w", encoding="utf-8") as handle:
        json.dump(geo_metrics, handle, indent=2, default=str)
    print("GEO: diagnostics written to", geo_dir, flush=True)
    print(
        "GEO: terrain", "available" if terrain.get("available") else "GAP",
        "| solar", "available" if solar.get("available") else "GAP",
        "| viewshed", "available" if viewshed.get("available") else "GAP",
        "| morphology", "available" if morphology.get("available") else "GAP",
        "| wind", "available" if wind.get("available") else "GAP",
        flush=True,
    )
    return geo_metrics

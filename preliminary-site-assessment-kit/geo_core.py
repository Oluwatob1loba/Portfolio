"""Geospatial diagnostics core for the preliminary site-assessment engine.

Pure numpy/scipy/GDAL/shapely algorithms. Deterministic: every stochastic
routine takes an explicit seed. All outputs carry units in their names.

Conventions
-----------
* Coordinates: projected metres, EPSG:32631 (x east, y north).
* Azimuth: degrees clockwise from north (0=N, 90=E, 180=S, 270=W).
* Raster grid: row 0 at the north edge, column 0 at the west edge.
* Slope: degrees from horizontal. Aspect: downslope azimuth.
* TWI: ln(a / tan(beta)) with a in metres (specific catchment area).
"""

import csv
import heapq
import math
import os

import numpy as np
from scipy import special, stats
from scipy.spatial import cKDTree


# ----------------------------------------------------------------------------
# Solar geometry (NOAA solar position algorithm, fractional-year form)
# ----------------------------------------------------------------------------

def solar_position(lat_deg, lon_deg, day_of_year, clock_hours, tz_offset_hours=0.0):
    """Return (elevation_deg, azimuth_deg) for local clock time.

    Inputs may be scalars or arrays. Azimuth is clockwise from north.
    """
    lat = np.radians(lat_deg)
    doy = np.asarray(day_of_year, dtype=float)
    hour = np.asarray(clock_hours, dtype=float)
    gamma = 2.0 * np.pi / 365.0 * (doy - 1.0 + (hour - 12.0) / 24.0)
    eqtime = 229.18 * (
        0.000075
        + 0.001868 * np.cos(gamma)
        - 0.032077 * np.sin(gamma)
        - 0.014615 * np.cos(2.0 * gamma)
        - 0.040849 * np.sin(2.0 * gamma)
    )
    decl = (
        0.006918
        - 0.399912 * np.cos(gamma)
        + 0.070257 * np.sin(gamma)
        - 0.006758 * np.cos(2.0 * gamma)
        + 0.000907 * np.sin(2.0 * gamma)
        - 0.002697 * np.cos(3.0 * gamma)
        + 0.001480 * np.sin(3.0 * gamma)
    )
    time_offset = eqtime + 4.0 * lon_deg - 60.0 * tz_offset_hours
    true_solar_time = hour * 60.0 + time_offset
    hour_angle = np.radians(true_solar_time / 4.0 - 180.0)
    cos_zenith = (
        np.sin(lat) * np.sin(decl)
        + np.cos(lat) * np.cos(decl) * np.cos(hour_angle)
    )
    cos_zenith = np.clip(cos_zenith, -1.0, 1.0)
    elevation = np.degrees(np.arcsin(cos_zenith))
    azimuth = np.degrees(
        np.arctan2(
            np.sin(hour_angle),
            np.cos(hour_angle) * np.sin(lat) - np.tan(decl) * np.cos(lat),
        )
        + np.pi
    ) % 360.0
    return elevation, azimuth


def annual_sun_positions(lat_deg, lon_deg, tz_offset_hours=0.0, step_hours=1.0):
    """Hourly sun positions for a full non-leap year (UTC-style local clock)."""
    days = np.arange(1, 366, dtype=float)
    hours = np.arange(0.0, 24.0, step_hours)
    grid_day, grid_hour = np.meshgrid(days, hours, indexing="ij")
    day = grid_day.ravel()
    hour = grid_hour.ravel()
    elev, az = solar_position(lat_deg, lon_deg, day, hour, tz_offset_hours)
    return day, hour, elev, az


def sun_position_for_date(lat_deg, lon_deg, month, day, clock_hours, tz_offset_hours=0.0):
    """Convenience wrapper taking a calendar date (non-leap year)."""
    import datetime

    doy = datetime.date(2025, month, day).timetuple().tm_yday
    return solar_position(lat_deg, lon_deg, doy, clock_hours, tz_offset_hours)


# ----------------------------------------------------------------------------
# Terrain analysis: sink fill, D8 flow, slope/aspect/curvature, TWI
# ----------------------------------------------------------------------------

def fill_sinks(dem, epsilon=1e-4):
    """Priority-flood depression filling (Barnes, Lehman & Mulla 2014).

    Returns a copy of ``dem`` with every closed depression raised just enough
    to drain. NaN cells are treated as nodata and preserved. Every valid cell
    that touches nodata or the raster edge is an outlet, so a DEM clipped to
    a site mask (valid data surrounded by nodata) still drains outward
    instead of returning an all-nodata fill.
    """
    arr = np.array(dem, dtype=float, copy=True)
    rows, cols = arr.shape
    filled = np.full_like(arr, np.nan)
    visited = np.zeros(arr.shape, dtype=bool)
    heap = []
    valid = np.isfinite(arr)
    invalid_pad = np.pad(~valid, 1, constant_values=True)
    touches_nodata = (
        invalid_pad[:-2, 1:-1] | invalid_pad[2:, 1:-1]
        | invalid_pad[1:-1, :-2] | invalid_pad[1:-1, 2:]
        | invalid_pad[:-2, :-2] | invalid_pad[:-2, 2:]
        | invalid_pad[2:, :-2] | invalid_pad[2:, 2:]
    )
    outlets = valid & touches_nodata
    for r, c in zip(*np.nonzero(outlets)):
        visited[r, c] = True
        filled[r, c] = arr[r, c]
        heapq.heappush(heap, (float(arr[r, c]), int(r), int(c)))

    while heap:
        level, r, c = heapq.heappop(heap)
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if dr == 0 and dc == 0:
                    continue
                nr, nc = r + dr, c + dc
                if 0 <= nr < rows and 0 <= nc < cols and not visited[nr, nc] and np.isfinite(arr[nr, nc]):
                    visited[nr, nc] = True
                    filled[nr, nc] = max(arr[nr, nc], level + epsilon)
                    heapq.heappush(heap, (filled[nr, nc], nr, nc))
    return filled


def d8_flow(filled, cellsize):
    """D8 steepest-descent flow direction and accumulation.

    Returns ``(direction, accumulation_cells)``. ``direction`` holds the
    neighbour index 0..7 (N, NE, E, SE, S, SW, W, NW) or -1 for a sink/edge.
    ``accumulation_cells`` counts cells draining through each cell (>=1).
    """
    rows, cols = filled.shape
    offsets = [(-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1)]
    direction = np.full(filled.shape, -1, dtype=int)
    drop = np.zeros(filled.shape, dtype=float)
    valid = np.isfinite(filled)
    for index, (dr, dc) in enumerate(offsets):
        distance = math.hypot(dr, dc) * cellsize
        for r in range(rows):
            nr = r + dr
            if nr < 0 or nr >= rows:
                continue
            for c in range(cols):
                nc = c + dc
                if nc < 0 or nc >= cols:
                    continue
                if not (valid[r, c] and valid[nr, nc]):
                    continue
                slope = (filled[r, c] - filled[nr, nc]) / distance
                if slope > drop[r, c]:
                    drop[r, c] = slope
                    direction[r, c] = index
    accumulation = np.where(valid, 1.0, 0.0)
    order = np.argsort(np.where(valid, filled, -np.inf), axis=None)[::-1]
    for flat_index in order:
        r, c = divmod(int(flat_index), cols)
        if not valid[r, c]:
            continue
        d = direction[r, c]
        if d < 0:
            continue
        dr, dc = offsets[d]
        nr, nc = r + dr, c + dc
        if 0 <= nr < rows and 0 <= nc < cols:
            accumulation[nr, nc] += accumulation[r, c]
    return direction, accumulation


def terrain_derivatives(dem, cellsize):
    """Slope (deg), aspect (deg), curvature, TPI, flow accumulation and TWI.

    Slope and aspect use Horn's 3x3 kernel on the filled DEM. Edge cells
    replicate the nearest valid value. Returns a dict of 2-D arrays.
    """
    filled = fill_sinks(dem)
    finite = np.isfinite(filled)
    median = float(np.median(filled[finite])) if finite.any() else 0.0
    arr = np.where(finite, filled, median)
    padded = np.pad(arr, 1, mode="edge")
    z = padded
    dzdx = (
        (z[:-2, 2:] + 2.0 * z[1:-1, 2:] + z[2:, 2:])
        - (z[:-2, :-2] + 2.0 * z[1:-1, :-2] + z[2:, :-2])
    ) / (8.0 * cellsize)
    dzdy_south = (
        (z[2:, :-2] + 2.0 * z[2:, 1:-1] + z[2:, 2:])
        - (z[:-2, :-2] + 2.0 * z[:-2, 1:-1] + z[:-2, 2:])
    ) / (8.0 * cellsize)
    dzdy = -dzdy_south  # north-positive
    slope_rad = np.arctan(np.hypot(dzdx, dzdy))
    slope_deg = np.degrees(slope_rad)
    aspect_deg = np.degrees(np.arctan2(-dzdx, -dzdy)) % 360.0
    # Laplacian curvature (1/m); positive = convex, negative = concave.
    curvature = (
        np.pad(arr, 1, mode="edge")[2:, 1:-1]
        + np.pad(arr, 1, mode="edge")[:-2, 1:-1]
        + np.pad(arr, 1, mode="edge")[1:-1, 2:]
        + np.pad(arr, 1, mode="edge")[1:-1, :-2]
        - 4.0 * arr
    ) / (cellsize * cellsize)
    neighbours = []
    for dr in (-1, 0, 1):
        for dc in (-1, 0, 1):
            if dr == 0 and dc == 0:
                continue
            shifted = np.roll(np.roll(arr, dr, axis=0), dc, axis=1)
            neighbours.append(shifted)
    tpi = arr - np.mean(neighbours, axis=0)
    direction, accumulation = d8_flow(filled, cellsize)
    safe_tan = np.maximum(np.tan(slope_rad), 1e-3)
    specific_area = np.maximum(accumulation, 1.0) * cellsize
    twi = np.log(specific_area / safe_tan)
    spi = np.log(specific_area * np.maximum(np.tan(slope_rad), 1e-3))
    # Cells without DEM data carry no derivative: return NaN so rasters can
    # be written with a nodata value instead of a misleading zero slope.
    def masked(values):
        return np.where(finite, values, np.nan)

    return {
        "filled": filled,
        "slope_deg": masked(slope_deg),
        "aspect_deg": masked(aspect_deg),
        "curvature": masked(curvature),
        "tpi": masked(tpi),
        "flow_direction": direction,
        "flow_accumulation": masked(accumulation),
        "twi": masked(twi),
        "spi": masked(spi),
    }


def shadow_length(height, solar_elevation_deg):
    """Analytic shadow length on flat ground: h / tan(elevation)."""
    elevation = np.radians(solar_elevation_deg)
    if np.any(elevation <= 0):
        raise ValueError("solar elevation must be positive")
    return height / np.tan(elevation)


# ----------------------------------------------------------------------------
# Surface raster: terrain + building blocks, and horizon / sky view factor
# ----------------------------------------------------------------------------

class SurfaceDomain:
    """Regular 1 m surface grid over a square window around the site."""

    def __init__(self, cx, cy, radius_m, resolution_m=1.0):
        self.cx = float(cx)
        self.cy = float(cy)
        self.radius = float(radius_m)
        self.res = float(resolution_m)
        self.n = int(round(2.0 * self.radius / self.res))
        self.xmin = self.cx - self.radius
        self.xmax = self.cx + self.radius
        self.ymin = self.cy - self.radius
        self.ymax = self.cy + self.radius
        self.ground = np.zeros((self.n, self.n), dtype=float)
        self.building_mask = np.zeros((self.n, self.n), dtype=float)
        self.building_height = np.zeros((self.n, self.n), dtype=float)
        self.surface = np.zeros((self.n, self.n), dtype=float)

    # -- coordinates -----------------------------------------------------
    def row_of(self, y):
        return (self.ymax - np.asarray(y, dtype=float)) / self.res - 0.5

    def col_of(self, x):
        return (np.asarray(x, dtype=float) - self.xmin) / self.res - 0.5

    def x_of(self, col):
        return self.xmin + (np.asarray(col, dtype=float) + 0.5) * self.res

    def y_of(self, row):
        return self.ymax - (np.asarray(row, dtype=float) + 0.5) * self.res

    # -- sampling --------------------------------------------------------
    def sample(self, array, x, y):
        r = np.clip(np.round(self.row_of(y)).astype(int), 0, self.n - 1)
        c = np.clip(np.round(self.col_of(x)).astype(int), 0, self.n - 1)
        return array[r, c]

    def ground_at(self, x, y):
        return self.sample(self.ground, x, y)

    def finalise(self, height_m):
        self.building_height = self.building_mask * float(height_m)
        self.surface = self.ground + self.building_height
        return self.surface


def polygon_parts(geometry):
    """Yield every Polygon part of a shapely geometry, including MultiPolygon."""
    if geometry is None or geometry.is_empty:
        return
    if geometry.geom_type == "Polygon":
        yield geometry
    elif geometry.geom_type in ("MultiPolygon", "GeometryCollection"):
        for part in geometry.geoms:
            yield from polygon_parts(part)


def rasterise_polygons(domain, polygons, mask=None):
    """Rasterise shapely polygons (UTM coords) into a binary 1 m mask."""
    from PIL import Image, ImageDraw

    if mask is None:
        mask = np.zeros((domain.n, domain.n), dtype=float)
    image = Image.new("L", (domain.n, domain.n), 0)
    draw = ImageDraw.Draw(image)
    for polygon in polygons:
        if polygon is None or polygon.is_empty:
            continue
        for geom in polygon_parts(polygon):
            coords = list(geom.exterior.coords)
            pixels = [
                ((x - domain.xmin) / domain.res, (domain.ymax - y) / domain.res)
                for x, y in coords
            ]
            if len(pixels) >= 3:
                draw.polygon(pixels, fill=1)
    drawn = np.asarray(image, dtype=float)
    mask = np.maximum(mask, drawn)
    return mask


def horizon_profiles(domain, xs, ys, eye_height_m, azimuth_bins=72, max_distance_m=200.0):
    """Horizon elevation angle (degrees) for each point and azimuth bin.

    Returns an array of shape ``(len(xs), azimuth_bins)``. Azimuth bins are
    centred on ``(i + 0.5) * 360 / bins`` degrees clockwise from north.
    The horizon accounts for terrain and building blocks in ``domain.surface``.
    """
    xs = np.atleast_1d(np.asarray(xs, dtype=float))
    ys = np.atleast_1d(np.asarray(ys, dtype=float))
    n_points = xs.size
    azimuths = (np.arange(azimuth_bins) + 0.5) * 360.0 / azimuth_bins
    distances = np.arange(1.0, max_distance_m + 0.5, domain.res)
    eye_ground = domain.ground_at(xs, ys)
    eye_elevation = eye_ground + float(eye_height_m)
    horizon = np.zeros((n_points, azimuth_bins), dtype=float)
    for a_index, azimuth in enumerate(azimuths):
        theta = math.radians(azimuth)
        dx = math.sin(theta)
        dy = math.cos(theta)
        # (n_points, n_distances)
        sample_x = xs[:, None] + distances[None, :] * dx
        sample_y = ys[:, None] + distances[None, :] * dy
        rows = np.round(domain.row_of(sample_y)).astype(int)
        cols = np.round(domain.col_of(sample_x)).astype(int)
        inside = (
            (rows >= 0) & (rows < domain.n) & (cols >= 0) & (cols < domain.n)
        )
        rows_clipped = np.clip(rows, 0, domain.n - 1)
        cols_clipped = np.clip(cols, 0, domain.n - 1)
        heights = domain.surface[rows_clipped, cols_clipped]
        heights = np.where(inside, heights, -np.inf)
        angle = np.degrees(np.arctan2(heights - eye_elevation[:, None], distances[None, :]))
        angle = np.where(inside, angle, -90.0)
        horizon[:, a_index] = np.maximum(angle.max(axis=1), 0.0)
    return horizon


def horizon_at_azimuth(horizon, azimuth_deg, azimuth_bins=72):
    """Interpolate horizon profiles at arbitrary azimuths (degrees)."""
    azimuths = (np.arange(azimuth_bins) + 0.5) * 360.0 / azimuth_bins
    az = np.asarray(azimuth_deg, dtype=float) % 360.0
    # circular linear interpolation
    az_ext = np.concatenate([azimuths - 360.0, azimuths, azimuths + 360.0])
    h_ext = np.concatenate([horizon, horizon, horizon], axis=1)
    out = np.empty((horizon.shape[0], az.size), dtype=float)
    for row in range(horizon.shape[0]):
        out[row] = np.interp(az, az_ext, h_ext[row])
    return out


def sky_view_factor(horizon):
    """Isotropic sky view factor from horizon elevation angles (degrees).

    SVF = mean over azimuth of cos^2(h). Flat horizon gives 1.0.
    """
    radians = np.radians(np.clip(horizon, 0.0, 90.0))
    return np.mean(np.cos(radians) ** 2, axis=1)


def solar_exposure(horizon, sun_azimuth, sun_elevation, azimuth_bins=72):
    """Direct-sun exposure for each horizon profile over a set of sun positions.

    Returns ``(sunlit_hours, daylight_hours, relative_irradiation)`` per point.
    ``relative_irradiation`` weights each sunlit hour by sin(elevation) and
    normalises by the unobstructed daylight total. Clear-sky geometry only:
    no clouds, no diffuse component.
    """
    day_mask = sun_elevation > 0.05
    az = sun_azimuth[day_mask]
    el = sun_elevation[day_mask]
    bins = np.clip(
        ((az + 180.0 / azimuth_bins) % 360.0) // (360.0 / azimuth_bins),
        0, azimuth_bins - 1,
    ).astype(int)
    horizon_at_sun = horizon[:, bins]  # (n_points, n_daylight)
    sunlit = el[None, :] > horizon_at_sun + 0.05
    weights = np.sin(np.radians(el))
    sunlit_hours = sunlit.sum(axis=1).astype(float)
    daylight_hours = float(day_mask.sum())
    total_weight = weights.sum()
    lit_weight = (sunlit * weights[None, :]).sum(axis=1)
    relative = lit_weight / total_weight if total_weight > 0 else np.zeros(horizon.shape[0])
    return sunlit_hours, daylight_hours, relative


def facade_exposure(horizon, sun_azimuth, sun_elevation, normal_azimuth_deg, azimuth_bins=72):
    """Relative direct exposure of a vertical facade with given outward normal.

    Incidence weight is max(0, cos(elevation) * cos(azimuth - normal)).
    Returns (relative_exposure_shaded, relative_exposure_unshaded).
    """
    day_mask = sun_elevation > 0.05
    az = sun_azimuth[day_mask]
    el = sun_elevation[day_mask]
    cos_incidence = np.cos(np.radians(el)) * np.cos(np.radians(az - normal_azimuth_deg))
    incidence = np.maximum(cos_incidence, 0.0)
    total = incidence.sum()
    if total <= 0:
        return 0.0, 0.0
    bins = np.clip(
        ((az + 180.0 / azimuth_bins) % 360.0) // (360.0 / azimuth_bins),
        0, azimuth_bins - 1,
    ).astype(int)
    horizon_at_sun = horizon[0, bins]
    sunlit = (el > horizon_at_sun + 0.05) & (incidence > 0)
    shaded = incidence[sunlit].sum() / total
    return float(shaded), 1.0


def shadow_polygons(polygons, height_m, solar_azimuth_deg, solar_elevation_deg):
    """Project building footprints into ground shadow polygons (flat ground).

    Shadow direction is opposite the sun azimuth. Length = h / tan(elev).
    """
    from shapely.affinity import translate
    from shapely.geometry import MultiPolygon
    from shapely.ops import unary_union

    elevation = math.radians(solar_elevation_deg)
    if elevation <= 0:
        return []
    length = float(height_m) / math.tan(elevation)
    dx = -length * math.sin(math.radians(solar_azimuth_deg))
    dy = -length * math.cos(math.radians(solar_azimuth_deg))
    shadows = []
    for polygon in polygons:
        if polygon is None or polygon.is_empty:
            continue
        moved = translate(polygon, xoff=dx, yoff=dy)
        hull = polygon.union(moved).convex_hull
        shadows.append(hull)
    if not shadows:
        return []
    return [unary_union(shadows)]


# ----------------------------------------------------------------------------
# Viewshed: radial sweep from observer points over the surface raster
# ----------------------------------------------------------------------------

def viewshed_frequency(domain, observer_x, observer_y, eye_height_m=1.6, radius_m=250.0, azimuth_steps=360):
    """Visibility frequency raster (0..1) over the domain from observers.

    A radial sweep tests, along every 1-degree ray, whether each sample point
    rises above the running maximum elevation angle seen closer to the eye.
    Returns ``(frequency, distance_weighted_mean_m, visible_building_fraction)``.
    """
    frequency = np.zeros((domain.n, domain.n), dtype=float)
    n_obs = len(observer_x)
    azimuths = np.arange(azimuth_steps, dtype=float) * (360.0 / azimuth_steps)
    distances = np.arange(domain.res, radius_m + 0.5, domain.res)
    mean_distance = 0.0
    building_total_cells = 0.0
    disk_mask = _disk_mask(domain, radius_m)
    building_total_cells = float(np.sum((domain.building_mask > 0) & disk_mask))
    for ox, oy in zip(observer_x, observer_y):
        eye_ground = float(domain.ground_at(ox, oy))
        eye_elevation = eye_ground + float(eye_height_m)
        theta = np.radians(azimuths)
        dx = np.sin(theta)[:, None]
        dy = np.cos(theta)[:, None]
        sample_x = ox + dx * distances[None, :]
        sample_y = oy + dy * distances[None, :]
        rows = np.round(domain.row_of(sample_y)).astype(int)
        cols = np.round(domain.col_of(sample_x)).astype(int)
        inside = (rows >= 0) & (rows < domain.n) & (cols >= 0) & (cols < domain.n)
        rows_c = np.clip(rows, 0, domain.n - 1)
        cols_c = np.clip(cols, 0, domain.n - 1)
        heights = domain.surface[rows_c, cols_c]
        angle = np.degrees(np.arctan2(heights - eye_elevation, distances[None, :]))
        angle = np.where(inside, angle, -90.0)
        running = np.maximum.accumulate(angle, axis=1)
        visible = (angle >= running - 1e-6) & inside
        # first sample along each ray is always visible if inside
        visible[:, 0] = inside[:, 0]
        rows_vis = rows[visible]
        cols_vis = cols[visible]
        np.add.at(frequency, (rows_vis, cols_vis), 1.0)
        # distance weighting for mean visible distance
        dist_grid = np.broadcast_to(distances[None, :], visible.shape)
        mean_distance += float(dist_grid[visible].sum())
        # observer cell
        frequency[int(np.clip(round(domain.row_of(oy)), 0, domain.n - 1)),
                  int(np.clip(round(domain.col_of(ox)), 0, domain.n - 1))] = float(n_obs)
    frequency = frequency / float(n_obs)
    frequency = np.where(disk_mask, frequency, 0.0)
    visible_cells = float(np.sum((frequency > 0) & disk_mask))
    total_cells = float(np.sum(disk_mask))
    total_visible = float(frequency.sum())
    # frequency was divided by n_obs, so the summed ray-sample distance must
    # be divided by n_obs as well to give metres per visible sample.
    building_visible_cells = float(
        np.sum((frequency > 0) & (domain.building_mask > 0) & disk_mask)
    )
    stats_out = {
        "observer_count": int(n_obs),
        "visible_area_fraction": visible_cells / total_cells if total_cells else 0.0,
        "mean_visibility_frequency": float(frequency[disk_mask].mean()) if total_cells else 0.0,
        "mean_visible_distance_m": (
            mean_distance / (total_visible * n_obs) if total_visible > 0 else 0.0
        ),
        "visible_building_fraction": (
            building_visible_cells / building_total_cells if building_total_cells > 0 else 0.0
        ),
    }
    return frequency, stats_out


def _disk_mask(domain, radius_m):
    yy, xx = np.mgrid[0:domain.n, 0:domain.n]
    x = domain.x_of(xx)
    y = domain.y_of(yy)
    return (x - domain.cx) ** 2 + (y - domain.cy) ** 2 <= radius_m ** 2


# ----------------------------------------------------------------------------
# Urban morphology
# ----------------------------------------------------------------------------

def building_morphology(polygons, buffer_radius_m):
    """Geometry-only urban morphology metrics (no height assumption needed)."""
    if not polygons:
        return {"available": False}
    areas = np.array([p.area for p in polygons if p is not None and not p.is_empty], dtype=float)
    clean = [p for p in polygons if p is not None and not p.is_empty]
    if not clean:
        return {"available": False}
    centroids = np.array([[p.centroid.x, p.centroid.y] for p in clean], dtype=float)
    tree = cKDTree(centroids)
    distances, _ = tree.query(centroids, k=2)
    nearest = distances[:, 1] if distances.shape[1] > 1 else np.zeros(len(clean))
    orientations = []
    for p in clean:
        rect = p.minimum_rotated_rectangle
        if rect.geom_type != "Polygon":
            continue
        coords = list(rect.exterior.coords)
        if len(coords) < 4:
            continue
        edges = []
        for i in range(3):
            dx = coords[i + 1][0] - coords[i][0]
            dy = coords[i + 1][1] - coords[i][1]
            edges.append((math.hypot(dx, dy), math.degrees(math.atan2(dy, dx)) % 180.0))
        edges.sort(key=lambda item: item[0], reverse=True)
        orientations.append(edges[0][1])
    orientations = np.array(orientations, dtype=float)
    bins = np.arange(0.0, 181.0, 15.0)
    hist, _ = np.histogram(orientations, bins=bins)
    weights = hist.astype(float) / max(hist.sum(), 1)
    dominant_bin = int(np.argmax(hist)) if len(hist) else 0
    spacing_bins = np.arange(0.0, 51.0, 5.0)
    spacing_hist, _ = np.histogram(nearest, bins=spacing_bins)
    spacing_weights = spacing_hist.astype(float) / max(spacing_hist.sum(), 1)
    return {
        "available": True,
        "count": int(len(clean)),
        "total_footprint_area_m2": float(areas.sum()),
        "mean_footprint_area_m2": float(areas.mean()),
        "median_footprint_area_m2": float(np.median(areas)),
        "mean_nearest_neighbour_m": float(nearest.mean()),
        "median_nearest_neighbour_m": float(np.median(nearest)),
        "spacing_ratio": float(np.median(nearest) / math.sqrt(float(np.median(areas)))),
        "orientation_bins_deg": bins.tolist(),
        "orientation_hist": weights.tolist(),
        "spacing_bins_m": spacing_bins.tolist(),
        "spacing_hist": spacing_weights.tolist(),
        "dominant_orientation_deg": float(dominant_bin * 15 + 7.5),
        "buffer_radius_m": float(buffer_radius_m),
    }


def frontal_area_index(polygons, height_m, sector_deg, domain_area_m2):
    """Frontal area index per wind sector: sum(width x height) / area.

    Width is the silhouette of each footprint projected perpendicular to the
    approach direction. Uses the scenario height supplied by the caller.
    """
    theta = math.radians(sector_deg)
    # approach direction unit vector and its perpendicular
    perp_x, perp_y = math.cos(theta), -math.sin(theta)
    total = 0.0
    for polygon in polygons:
        if polygon is None or polygon.is_empty:
            continue
        for part in polygon_parts(polygon):
            coords = np.array(part.exterior.coords, dtype=float)
            projection = coords[:, 0] * perp_x + coords[:, 1] * perp_y
            width = float(projection.max() - projection.min())
            total += width * float(height_m)
    return total / float(domain_area_m2)


# ----------------------------------------------------------------------------
# Wind climatology
# ----------------------------------------------------------------------------

def wind_statistics(csv_path, sector_count=16):
    """Sector frequency, speed statistics, Weibull fit and seasonal shift."""
    times, speeds, directions = [], [], []
    with open(csv_path, encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            try:
                speed = float(row["wind_speed_10m_kmh"])
                direction = float(row["wind_direction_10m_deg"])
            except (KeyError, TypeError, ValueError):
                continue
            if not (np.isfinite(speed) and np.isfinite(direction)):
                continue
            times.append(row["time"])
            speeds.append(speed)
            directions.append(direction)
    speeds = np.array(speeds, dtype=float)
    directions = np.array(directions, dtype=float) % 360.0
    n = len(speeds)
    if n == 0:
        return {"available": False}
    calm = speeds < 1.0
    width = 360.0 / sector_count
    sector_index = (np.floor(((directions + width / 2.0) % 360.0) / width).astype(int)) % sector_count
    frequencies = np.zeros(sector_count)
    mean_speed = np.zeros(sector_count)
    p95_speed = np.zeros(sector_count)
    weibull_a = np.zeros(sector_count)
    weibull_k = np.zeros(sector_count)
    speed_bins = [0.0, 5.0, 10.0, 15.0, 20.0, 1e9]
    bin_frequency = np.zeros((sector_count, len(speed_bins) - 1))
    for s in range(sector_count):
        mask = (sector_index == s) & (~calm)
        frequencies[s] = mask.sum() / max((~calm).sum(), 1) * 100.0
        if mask.sum() > 0:
            values = speeds[mask]
            for b in range(len(speed_bins) - 1):
                bin_frequency[s, b] = np.sum(
                    (values >= speed_bins[b]) & (values < speed_bins[b + 1])
                ) / max((~calm).sum(), 1) * 100.0
        if mask.sum() >= 5:
            values = speeds[mask]
            mean = float(values.mean())
            std = float(values.std(ddof=1))
            mean_speed[s] = mean
            p95_speed[s] = float(np.percentile(values, 95))
            if mean > 0 and std > 0:
                k = (std / mean) ** -1.086
                k = float(np.clip(k, 0.5, 6.0))
            elif mean > 0:
                k = 6.0  # near-constant speed: narrow Weibull limit
            else:
                k = 0.0
            if k > 0:
                a = mean / float(special.gamma(1.0 + 1.0 / k))
                weibull_a[s] = a
                weibull_k[s] = k
    prevailing = int(np.argmax(frequencies))
    prevailing_deg = prevailing * width
    # seasonal: DJF vs JJA by month parsed from ISO timestamp
    months = np.array([int(t[5:7]) if len(t) >= 7 else 0 for t in times])
    seasonal = {}
    for label, month_set in (("DJF", (12, 1, 2)), ("MAM", (3, 4, 5)), ("JJA", (6, 7, 8)), ("SON", (9, 10, 11))):
        mask = np.isin(months, month_set) & (~calm)
        if mask.sum() == 0:
            continue
        idx = (np.floor(((directions[mask] + width / 2.0) % 360.0) / width).astype(int)) % sector_count
        counts = np.bincount(idx, minlength=sector_count).astype(float)
        seasonal[label] = {
            "mean_speed_kmh": float(speeds[mask].mean()),
            "prevailing_deg": float(np.argmax(counts) * width),
            "sector_frequency_pct": (counts / counts.sum() * 100.0).tolist(),
        }
    return {
        "available": True,
        "hours": int(n),
        "valid_hours": int(n),
        "calm_pct": float(calm.mean() * 100.0),
        "mean_kmh": float(speeds[~calm].mean()) if (~calm).any() else 0.0,
        "median_kmh": float(np.median(speeds[~calm])) if (~calm).any() else 0.0,
        "p95_kmh": float(np.percentile(speeds[~calm], 95)) if (~calm).any() else 0.0,
        "sector_count": int(sector_count),
        "sector_frequency_pct": frequencies.tolist(),
        "sector_mean_kmh": mean_speed.tolist(),
        "sector_p95_kmh": p95_speed.tolist(),
        "speed_bin_edges_kmh": [0.0, 5.0, 10.0, 15.0, 20.0, 30.0],
        "sector_bin_frequency_pct": bin_frequency.tolist(),
        "weibull_a": weibull_a.tolist(),
        "weibull_k": weibull_k.tolist(),
        "prevailing_deg": float(prevailing_deg),
        "prevailing_label": sector_label(prevailing_deg),
        "seasonal": seasonal,
        "period_start": times[0][:10] if times else "",
        "period_end": times[-1][:10] if times else "",
    }


def sector_label(degrees):
    names = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
             "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]
    index = int(((float(degrees) % 360.0) + 11.25) // 22.5) % 16
    return names[index]


# ----------------------------------------------------------------------------
# Uncertainty: Monte Carlo geometry and DEM perturbation
# ----------------------------------------------------------------------------

def _polygon_area(xy):
    x = xy[..., 0]
    y = xy[..., 1]
    return 0.5 * np.abs(np.sum(x * np.roll(y, -1, axis=-1) - np.roll(x, -1, axis=-1) * y, axis=-1))


def monte_carlo_geometry(boundary_xy, footprint_xy, sigma_m, draws=1000, seed=42):
    """Perturb vertices with independent N(0, sigma) and recompute metrics.

    ``boundary_xy`` and ``footprint_xy`` are (n, 2) arrays in local metres.
    Returns summary intervals (mean, p5, p95, sd) for plot and footprint metrics.
    """
    rng = np.random.default_rng(seed)
    boundary = np.asarray(boundary_xy, dtype=float)
    footprint = np.asarray(footprint_xy, dtype=float)
    b = boundary[None, :, :] + rng.normal(0.0, sigma_m, size=(draws,) + boundary.shape)
    area = _polygon_area(b)
    frontage = b[..., 0].max(axis=1) - b[..., 0].min(axis=1)
    depth = b[..., 1].max(axis=1) - b[..., 1].min(axis=1)
    if footprint.size:
        f = footprint[None, :, :] + rng.normal(0.0, sigma_m, size=(draws,) + footprint.shape)
        f_area = _polygon_area(f)
        f_xmin, f_xmax = f[..., 0].min(axis=1), f[..., 0].max(axis=1)
        f_ymin, f_ymax = f[..., 1].min(axis=1), f[..., 1].max(axis=1)
        b_ymin, b_ymax = b[..., 1].min(axis=1), b[..., 1].max(axis=1)
        b_xmin, b_xmax = b[..., 0].min(axis=1), b[..., 0].max(axis=1)
        clearances = {
            "front_clearance_m": b_ymax - f_ymax,
            "west_clearance_m": f_xmin - b_xmin,
            "east_clearance_m": b_xmax - f_xmax,
            "rear_clearance_m": f_ymin - b_ymin,
        }
    else:
        # No proposed footprint: only plot metrics are defined.
        f_area = np.zeros(draws)
        clearances = {}
    metrics = {
        "plot_area_m2": area,
        "frontage_m": frontage,
        "depth_m": depth,
        "footprint_area_m2": f_area,
        "footprint_coverage": f_area / area,
        **clearances,
    }
    summary = {}
    for key, values in metrics.items():
        summary[key] = {
            "mean": float(values.mean()),
            "sd": float(values.std(ddof=1)),
            "p05": float(np.percentile(values, 5)),
            "p95": float(np.percentile(values, 95)),
        }
        if key in ("plot_area_m2", "footprint_coverage", "front_clearance_m",
                   "west_clearance_m", "rear_clearance_m", "east_clearance_m",
                   "frontage_m", "depth_m"):
            counts, edges = np.histogram(values, bins=20)
            summary[key]["hist_edges"] = edges.tolist()
            summary[key]["hist_counts"] = counts.tolist()
    return {
        "draws": int(draws),
        "sigma_m": float(sigma_m),
        "seed": int(seed),
        "metrics": summary,
    }


def monte_carlo_terrain(dem, cellsize, sigma_m, draws=100, seed=42):
    """Perturb valid DEM elevations with N(0, sigma) and recompute slope/TWI stats.

    Nodata cells stay nodata in every draw and the statistics are taken over
    the valid cells only, so the nominal value is the mean slope and TWI that
    the terrain block reports and the spread is the effect of elevation error
    at the DEM cell size (not at the 1 m analysis grid).
    """
    rng = np.random.default_rng(seed)
    valid = np.isfinite(dem)
    base = terrain_derivatives(dem, cellsize)
    slope_base = float(np.nanmean(base["slope_deg"]))
    twi_base = float(np.nanmean(base["twi"]))
    slopes, twis = [], []
    for _ in range(draws):
        noise = rng.normal(0.0, sigma_m, size=dem.shape)
        noisy = np.where(valid, dem + noise, np.nan)
        deriv = terrain_derivatives(noisy, cellsize)
        slopes.append(float(np.nanmean(deriv["slope_deg"])))
        twis.append(float(np.nanmean(deriv["twi"])))
    slopes = np.array(slopes)
    twis = np.array(twis)
    slope_counts, slope_edges = np.histogram(slopes, bins=20)
    twi_counts, twi_edges = np.histogram(twis, bins=20)
    return {
        "draws": int(draws),
        "sigma_m": float(sigma_m),
        "seed": int(seed),
        "cell_size_m": float(cellsize),
        "valid_cells": int(valid.sum()),
        "note": (
            f"Valid DEM cells only ({int(valid.sum())} of {int(valid.size)}); "
            f"Gaussian vertical error sigma {float(sigma_m):.1f} m added at the {float(cellsize):.0f} m DEM cell size."
        ),
        "slope_hist_edges": slope_edges.tolist(),
        "slope_hist_counts": slope_counts.tolist(),
        "twi_hist_edges": twi_edges.tolist(),
        "twi_hist_counts": twi_counts.tolist(),
        "slope_mean_deg": {
            "nominal": slope_base,
            "mean": float(slopes.mean()),
            "sd": float(slopes.std(ddof=1)),
            "p05": float(np.percentile(slopes, 5)),
            "p95": float(np.percentile(slopes, 95)),
        },
        "twi_mean": {
            "nominal": twi_base,
            "mean": float(twis.mean()),
            "sd": float(twis.std(ddof=1)),
            "p05": float(np.percentile(twis, 5)),
            "p95": float(np.percentile(twis, 95)),
        },
    }

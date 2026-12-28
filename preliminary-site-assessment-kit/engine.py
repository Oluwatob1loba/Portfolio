"""Shared helpers for the preliminary site-assessment engine.

Everything in this module is deterministic. No value is inferred from a
design brief, a statutory standard, or a default dimension.
"""

import csv
import json
import os
import re
import shutil
import textwrap
from collections import defaultdict

import numpy as np
import yaml

# OGR's DXF driver reads a header template from GDAL_DATA at first use.
# OSGeo4W ships it under apps/gdal/share/gdal, not the default share/gdal.
_current = os.environ.get("GDAL_DATA")
if not _current or not os.path.exists(os.path.join(_current, "header.dxf")):
    for _candidate in ("C:/OSGeo4W/apps/gdal/share/gdal", "C:/OSGeo4W/share/gdal"):
        if os.path.exists(os.path.join(_candidate, "header.dxf")):
            os.environ["GDAL_DATA"] = _candidate
            break

from osgeo import gdal, ogr, osr
from shapely import affinity, wkt as shapely_wkt
from shapely.geometry import LineString, Point, Polygon

ENGINE = os.path.dirname(os.path.abspath(__file__))
TEMPLATES = os.path.join(ENGINE, "templates")

FOLDERS = [
    "00_admin", "01_field", "02_raw/contours", "02_raw/buildings",
    "02_raw/climate", "02_raw/dem", "03_working", "04_analysis",
    "05_survey", "06_design", "07_export", "08_layouts/previews",
    "08_layouts/assets", "09_archive",
]


def side_gap_stats(plot_poly, footprint_poly, samples=101):
    """True edge-to-edge distances per side, as (minimum, maximum) in metres.

    Each side-facing edge of the house casts outward rays to the plot
    boundary. The tightest point is what matters for a gap, not the widest
    corner-to-corner box clearance.
    """
    if footprint_poly is None or footprint_poly.is_empty or plot_poly is None:
        return {}
    from shapely.geometry.polygon import orient

    house = orient(footprint_poly, sign=1.0)
    boundary = plot_poly.exterior
    coords = list(house.exterior.coords)
    directions = {
        "front": (0.0, 1.0),
        "back": (0.0, -1.0),
        "west": (-1.0, 0.0),
        "east": (1.0, 0.0),
    }
    result = {}
    for side, (dx, dy) in directions.items():
        distances = []
        on_boundary = 0
        edge_count = 0
        for p0, p1 in zip(coords, coords[1:]):
            ex, ey = p1[0] - p0[0], p1[1] - p0[1]
            length = float(np.hypot(ex, ey))
            if length < 1e-9:
                continue
            # For a counter-clockwise ring the outward normal is (ey, -ex).
            nx, ny = ey / length, -ex / length
            if dx * nx + dy * ny < 0.5:
                continue
            edge_count += 1
            for index in range(samples):
                t = index / float(samples - 1) if samples > 1 else 0.0
                px = p0[0] + ex * t
                py = p0[1] + ey * t
                if boundary.distance(Point(px, py)) < 1e-6:
                    on_boundary += 1
                    continue
                ray = LineString([(px, py), (px + dx * 2000.0, py + dy * 2000.0)])
                hit = ray.intersection(boundary)
                if hit.is_empty:
                    continue
                parts = getattr(hit, "geoms", [hit])
                pts = [c for part in parts for c in getattr(part, "coords", [])]
                distances.append(min(float(np.hypot(c[0] - px, c[1] - py)) for c in pts))
        if distances:
            result[side] = (min(distances), max(distances))
        elif edge_count and on_boundary == edge_count * samples:
            result[side] = (0.0, 0.0)
    return result


def resolve(path, base=ENGINE):
    if not path:
        return None
    path = os.path.expanduser(str(path))
    if not os.path.isabs(path):
        path = os.path.join(base, path)
    return os.path.normpath(path)


def load_config(path):
    with open(path, encoding="utf-8") as handle:
        cfg = yaml.safe_load(handle)
    for section in ("project", "survey", "analysis", "outputs", "rules"):
        assert section in cfg, f"site.yml is missing section: {section}"
    survey = cfg["survey"]
    for key in ("anchor_e", "anchor_n"):
        assert key in survey and survey[key] not in (None, ""), f"survey.{key} is required"
    for key, value in survey.items():
        if key.endswith("_dxf") or key.endswith("_tif") or key.endswith("_cell") or key == "wind_json":
            cfg["survey"][key] = resolve(value)
    for key, value in cfg["analysis"].items():
        if key in ("context_cell", "contour_dxf", "dem_tif", "wind_json") and value:
            cfg["analysis"][key] = resolve(value)
    cfg["environment"] = cfg.get("environment", {})
    cfg["field_evidence"] = cfg.get("field_evidence", {})
    cfg["observations"] = cfg.get("observations", {}) or {}
    for key in ("root",):
        cfg["outputs"][key] = resolve(cfg["outputs"][key])
    for key in ("general", "regulatory", "heuristics"):
        if cfg["rules"].get(key):
            cfg["rules"][key] = resolve(cfg["rules"][key])

    # Two evidence tiers. "dxf" keeps the measured survey path unchanged.
    # "manual" builds the same geometry from vertices supplied in site.yml,
    # traced from a web map or taken with a tape. No DXF and no Open Buildings
    # cell are required in the manual tier.
    mode = str(survey.get("geometry_source") or "dxf").strip().lower()
    assert mode in ("dxf", "manual"), "survey.geometry_source must be dxf or manual"
    survey["geometry_source"] = mode
    if mode == "dxf":
        assert survey.get("boundary_dxf"), "survey.boundary_dxf is required in dxf mode"
        assert os.path.exists(survey["boundary_dxf"]), "boundary DXF not found"
    else:
        value = survey.get("boundary_vertices")
        assert isinstance(value, list) and len(value) >= 3, (
            "survey.boundary_vertices needs at least three {x_m, y_m} vertices in manual mode"
        )
        for item in value:
            assert isinstance(item, dict) and "x_m" in item and "y_m" in item, (
                "survey.boundary_vertices vertices need x_m and y_m"
            )
        # A subject building footprint is optional: an open site or a site
        # whose placement is still being chosen has no proposed footprint yet.
        footprint = survey.get("footprint_vertices")
        if isinstance(footprint, list) and len(footprint) >= 3:
            for item in footprint:
                assert isinstance(item, dict) and "x_m" in item and "y_m" in item, (
                    "survey.footprint_vertices vertices need x_m and y_m"
                )
            survey["footprint_vertices"] = footprint
        else:
            survey["footprint_vertices"] = None
        # Optional placement zones (alternatives, not parts of one scheme) and
        # rough existing building outlines traced from map imagery.
        for key in ("zones", "existing_buildings"):
            items = survey.get(key) or []
            assert isinstance(items, list), f"survey.{key} must be a list"
            for item in items:
                vertices = item.get("vertices") if isinstance(item, dict) else None
                assert isinstance(vertices, list) and len(vertices) >= 3, (
                    f"survey.{key} items need at least three vertices"
                )
                for vertex in vertices:
                    assert "x_m" in vertex and "y_m" in vertex, (
                        f"survey.{key} vertices need x_m and y_m"
                    )
            survey[key] = items
        survey["boundary_dxf"] = None
    assert cfg["analysis"].get("context_cell") is None or os.path.exists(
        cfg["analysis"]["context_cell"]
    ), "Open Buildings cell path does not exist"

    analysis = cfg["analysis"]
    source_mode = str(analysis.get("contour_source") or "auto").strip().lower()
    assert source_mode in ("auto", "dxf", "dem", "none"), (
        "analysis.contour_source must be auto, dxf, dem or none"
    )
    dxf = analysis.get("contour_dxf")
    dem = analysis.get("dem_tif")
    dxf = dxf if dxf and os.path.exists(dxf) else None
    dem = dem if dem and os.path.exists(dem) else None
    assert source_mode != "dxf" or dxf, (
        "analysis.contour_source=dxf requires an existing analysis.contour_dxf"
    )
    assert source_mode != "dem" or dem, (
        "analysis.contour_source=dem requires an existing analysis.dem_tif"
    )
    if source_mode in ("auto", "dxf") and dxf:
        effective_source = "dxf"
    elif source_mode in ("auto", "dem") and dem:
        effective_source = "dem"
    else:
        effective_source = "none"
    analysis["contour_source"] = source_mode
    analysis["contour_source_effective"] = effective_source
    analysis["contour_dxf"] = dxf
    analysis["dem_tif"] = dem
    analysis["contour_buffer_m"] = float(analysis.get("contour_buffer_m") or 60)
    analysis["contour_extraction_radius_m"] = float(
        analysis.get("contour_extraction_radius_m") or 1000
    )
    analysis["contour_interval_m"] = float(analysis.get("contour_interval_m") or 1)
    return cfg


def prepare_run(cfg):
    root = cfg["outputs"]["root"]
    for folder in FOLDERS:
        os.makedirs(os.path.join(root, folder), exist_ok=True)
    os.makedirs(os.path.join(ENGINE, "outputs"), exist_ok=True)
    layouts = os.path.join(root, "08_layouts")
    for name in os.listdir(layouts):
        if name.startswith("sheet_") and name.endswith(".pdf"):
            os.remove(os.path.join(layouts, name))
    previews = os.path.join(layouts, "previews")
    for name in os.listdir(previews):
        if name.startswith("sheet_") and name.endswith(".png"):
            os.remove(os.path.join(previews, name))
    return root


def anchor_latlon(easting, northing, epsg):
    source = osr.SpatialReference()
    source.ImportFromEPSG(int(epsg))
    target = osr.SpatialReference()
    target.ImportFromEPSG(4326)
    source.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    target.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    transform = osr.CoordinateTransformation(source, target)
    x, y, _ = transform.TransformPoint(float(easting), float(northing), 0)
    return y, x


def ensure_low_input_inputs(cfg, root):
    """Build DXF-shaped inputs from map/tape vertices in the manual tier.

    The downstream templates were written for a DXF with two named layers.
    Rather than fork them, this writes a minimal DXF in metre units from the
    vertices supplied in site.yml. The method downstream is identical; only
    the evidence label changes.
    """
    survey = cfg["survey"]
    if survey["geometry_source"] != "manual":
        survey["footprint_dxf"] = survey["boundary_dxf"]
        survey["zones"] = survey.get("zones") or []
        survey["existing_buildings"] = survey.get("existing_buildings") or []
        survey["zones_dxf"] = None
        survey["existing_dxf"] = None
        return cfg

    driver = ogr.GetDriverByName("DXF")
    if driver is None:
        raise RuntimeError("OGR DXF driver unavailable; cannot build low-input geometry")

    def write_dxf(name, layer_name, lines):
        path = os.path.join(root, "03_working", name)
        if os.path.exists(path):
            driver.DeleteDataSource(path)
        ds = driver.CreateDataSource(path)
        target = ds.CreateLayer(layer_name, None, ogr.wkbLineString)
        for coordinates in lines:
            line = ogr.Geometry(ogr.wkbLineString)
            for x, y in coordinates:
                line.AddPoint_2D(float(x), float(y))
            feature = ogr.Feature(target.GetLayerDefn())
            feature.SetGeometry(line)
            target.CreateFeature(feature)
        ds = None
        return path

    boundary_path = write_dxf(
        "low_input_boundary.dxf", "A-SITE-BNDY",
        [
            [
                (survey["boundary_vertices"][index]["x_m"], survey["boundary_vertices"][index]["y_m"]),
                (survey["boundary_vertices"][(index + 1) % len(survey["boundary_vertices"])]["x_m"],
                 survey["boundary_vertices"][(index + 1) % len(survey["boundary_vertices"])]["y_m"]),
            ]
            for index in range(len(survey["boundary_vertices"]))
        ],
    )
    footprint_path = None
    if survey.get("footprint_vertices"):
        ring = survey["footprint_vertices"] + [survey["footprint_vertices"][0]]
        footprint_path = write_dxf(
            "low_input_footprint.dxf", "A-SITE-BLDG",
            [[(item["x_m"], item["y_m"]) for item in ring]],
        )

    zones_path = None
    if survey.get("zones"):
        zones_path = write_dxf(
            "low_input_zones.dxf", "A-SITE-ZONE",
            [
                [(item["x_m"], item["y_m"]) for item in zone["vertices"] + [zone["vertices"][0]]]
                for zone in survey["zones"]
            ],
        )

    existing_path = None
    if survey.get("existing_buildings"):
        existing_path = write_dxf(
            "low_input_existing.dxf", "A-SITE-EXST",
            [
                [(item["x_m"], item["y_m"]) for item in bld + [bld[0]]]
                for bld in (building["vertices"] for building in survey["existing_buildings"])
            ],
        )

    survey["boundary_dxf"] = boundary_path
    survey["footprint_dxf"] = footprint_path
    survey["zones_dxf"] = zones_path
    survey["existing_dxf"] = existing_path
    survey["boundary_layer"] = "A-SITE-BNDY"
    survey["footprint_layer"] = "A-SITE-BLDG"
    survey["drawing_units_per_metre"] = 1
    survey["local_origin_x"] = 0
    survey["local_origin_y"] = 0
    return cfg


def ensure_context_layer(root):
    """Create an empty context layer when no Open Buildings cell is supplied.

    Downstream steps expect the GPKG to exist. An empty layer is a stated gap,
    not a claim that the area has no buildings.
    """
    path = os.path.join(root, "03_working", "CTX_buildings.gpkg")
    if os.path.exists(path):
        return path
    ds = ogr.GetDriverByName("GPKG").CreateDataSource(path)
    srs = osr.SpatialReference()
    srs.ImportFromEPSG(32631)
    layer = ds.CreateLayer("CTX_buildings", srs, ogr.wkbMultiPolygon)
    for name, kind in [
        ("confidence", ogr.OFTReal),
        ("area_in_meters", ogr.OFTReal),
        ("latitude", ogr.OFTReal),
        ("longitude", ogr.OFTReal),
        ("full_plus_code", ogr.OFTString),
        ("floors", ogr.OFTInteger),
    ]:
        layer.CreateField(ogr.FieldDefn(name, kind))
    ds = None
    return path


def render(template_name, tokens, destination):
    with open(os.path.join(TEMPLATES, template_name), encoding="utf-8") as handle:
        text = handle.read()

    def replace(match):
        key = match.group(1)
        assert key in tokens, f"missing token {key} for {template_name}"
        return str(tokens[key])

    text = re.sub(r"\{\{([A-Z_][A-Z0-9_]*)\}\}", replace, text)
    leftovers = re.findall(r"\{\{[A-Z_][A-Z0-9_]*\}\}", text)
    assert not leftovers, f"unresolved tokens in {template_name}: {leftovers[:5]}"
    with open(destination, "w", encoding="utf-8") as handle:
        handle.write(text)
    return destination


# Qt wrapper objects created by a generated script must outlive its namespace.
# runpy drops the namespace on return; destroying the QGIS objects there (or at
# the next garbage collection) faults the interpreter on Windows. Keeping the
# namespace for the life of the process avoids the deferred destruction.
SCRIPT_NAMESPACES = []


def run_script(script, root, label=None):
    """Execute a generated step in-process.

    On this OSGeo4W build, spawning a second Python process loses Qt's DLL
    search state even with an identical environment. Running the steps in
    one process avoids that and keeps the engine single-interpreter.
    """
    import runpy
    import sys

    path = os.path.join(root, "03_working", script)
    workdir = os.path.dirname(path)
    if workdir not in sys.path:
        sys.path.insert(0, workdir)
    print(f"\n=== {label or script} ===", flush=True)
    namespace = runpy.run_path(path, run_name="__main__")
    SCRIPT_NAMESPACES.append(namespace)


def build_terrain(cfg, root):
    """Warp the DEM, derive four hillshades and an indicative D8 flow raster."""
    analysis = cfg["analysis"]
    dem = analysis.get("dem_tif")
    if not dem or not os.path.exists(dem):
        print("TERRAIN: no DEM supplied; hillshade and flow rasters skipped", flush=True)
        return None
    out_dir = os.path.join(root, "04_analysis")
    warped = os.path.join(out_dir, "DEM_utm31.tif")
    gdal.Warp(warped, dem, dstSRS="EPSG:32631", format="GTiff")
    raster = gdal.Open(warped)
    resolution = float(raster.GetGeoTransform()[1])
    for azimuth, altitude in ((135, 30), (135, 60), (225, 30), (225, 60)):
        target = os.path.join(out_dir, f"SHD_{azimuth}_{altitude}.tif")
        gdal.DEMProcessing(
            target, warped, "hillshade",
            azimuth=azimuth, altitude=altitude, format="GTiff",
        )
    print("TERRAIN: warped DEM", resolution, "m; four hillshades written", flush=True)

    array = raster.ReadAsArray().astype(float)
    nodata = raster.GetRasterBand(1).GetNoDataValue()
    if nodata is not None:
        array = np.where(array == nodata, np.nan, array)
    valid = np.isfinite(array)
    flat = np.where(valid, array, np.nan)
    rows, cols = flat.shape
    accumulation = np.ones((rows, cols), dtype=float)
    order = np.argsort(np.where(valid, flat, -np.inf), axis=None)[::-1]
    for index in order:
        r, c = divmod(int(index), cols)
        if not valid[r, c]:
            accumulation[r, c] = 0
            continue
        best = None
        best_slope = 0.0
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if dr == 0 and dc == 0:
                    continue
                nr, nc = r + dr, c + dc
                if 0 <= nr < rows and 0 <= nc < cols and valid[nr, nc]:
                    distance = (dr * dr + dc * dc) ** 0.5
                    slope = (flat[r, c] - flat[nr, nc]) / distance
                    if slope > best_slope:
                        best_slope, best = slope, (nr, nc)
        if best:
            accumulation[best] += accumulation[r, c]

    driver = gdal.GetDriverByName("GTiff")
    flow_path = os.path.join(out_dir, "flow_accumulation.tif")
    ds = driver.Create(flow_path, cols, rows, 1, gdal.GDT_Float32)
    ds.SetGeoTransform(raster.GetGeoTransform())
    ds.SetProjection(raster.GetProjection())
    flow_band = ds.GetRasterBand(1)
    flow_band.SetNoDataValue(-9999.0)
    flow_band.WriteArray(np.where(valid, accumulation, -9999.0))
    ds = None

    positive = np.clip(accumulation[np.isfinite(accumulation)], 0, None)
    high = np.log10(positive.max() + 1) if positive.size else 1.0
    scaled = np.where(
        valid,
        np.clip(np.log10(np.nan_to_num(accumulation, nan=0) + 1) / high * 255, 0, 255),
        0,
    ).astype("uint8")
    log_path = os.path.join(out_dir, "flow_accumulation_log.tif")
    ds = driver.Create(log_path, cols, rows, 1, gdal.GDT_Byte)
    ds.SetGeoTransform(raster.GetGeoTransform())
    ds.SetProjection(raster.GetProjection())
    log_band = ds.GetRasterBand(1)
    log_band.SetNoDataValue(0)
    log_band.WriteArray(scaled)
    ds = None
    print("TERRAIN: D8 flow accumulation written (indicative)", flush=True)
    return resolution


def collect_metrics(cfg, root):
    survey, analysis = cfg["survey"], cfg["analysis"]
    project, outputs = cfg["project"], cfg["outputs"]

    with open(os.path.join(root, "05_survey", "plot_vertices.csv"), encoding="utf-8") as handle:
        vertices = list(csv.DictReader(handle))
    xs = [float(v["x_m"]) for v in vertices]
    ys = [float(v["y_m"]) for v in vertices]
    frontage, depth = max(xs) - min(xs), max(ys) - min(ys)
    plot_area = 0.5 * abs(sum(
        float(vertices[i]["x_m"]) * float(vertices[(i + 1) % len(vertices)]["y_m"])
        - float(vertices[(i + 1) % len(vertices)]["x_m"]) * float(vertices[i]["y_m"])
        for i in range(len(vertices))
    ))

    # The envelope GPKG carries up to three layers: the proposed footprint
    # (BUILDABLE, optional), placement zones (ZONES) and rough existing
    # building outlines (EXISTING). Only the plot boundary is mandatory.
    env_ds = ogr.Open(os.path.join(root, "06_design", "envelope.gpkg"))
    env_layer = env_ds.GetLayerByName("BUILDABLE")
    env_feature = env_layer.GetNextFeature() if env_layer is not None else None
    ax, ay = float(survey["anchor_e"]), float(survey["anchor_n"])
    has_footprint = env_feature is not None
    if has_footprint:
        env_geom = env_feature.GetGeometryRef().Clone()
        minx, maxx, miny, maxy = env_geom.GetEnvelope()
        fx0, fx1, fy0, fy1 = minx - ax, maxx - ax, miny - ay, maxy - ay
        footprint_w, footprint_d = fx1 - fx0, fy1 - fy0
        footprint_area = env_geom.GetArea()
        plot_poly_local = Polygon([(float(v["x_m"]), float(v["y_m"])) for v in vertices])
        footprint_poly_local = affinity.translate(
            shapely_wkt.loads(env_geom.ExportToWkt()), xoff=-ax, yoff=-ay
        )
        gaps_by_side = side_gap_stats(plot_poly_local, footprint_poly_local)
    else:
        fx0 = fx1 = fy0 = fy1 = 0.0
        footprint_w = footprint_d = None
        footprint_area = None
        gaps_by_side = {}

    def layer_items(name):
        layer = env_ds.GetLayerByName(name)
        found = []
        if layer is None:
            return found
        definition = layer.GetLayerDefn()
        field_names = [definition.GetFieldDefn(index).GetName() for index in range(definition.GetFieldCount())]
        for feature in layer:
            geometry = feature.GetGeometryRef()
            values = {key: feature.GetField(key) for key in field_names}
            found.append({
                "code": values.get("code") or "",
                "name": values.get("name") or "",
                "area_m2": float(geometry.GetArea()) if geometry is not None else 0.0,
            })
        return found

    zone_items = layer_items("ZONES")
    existing_items = layer_items("EXISTING")
    zone_area = sum(item["area_m2"] for item in zone_items)
    existing_area = sum(item["area_m2"] for item in existing_items)

    contour_path = os.path.join(root, "04_analysis", "contours_utm31.gpkg")
    elevations = []
    if os.path.exists(contour_path):
        contour_ds = ogr.Open(contour_path)
        if contour_ds is not None:
            elevations = [
                float(feature["elev"])
                for feature in contour_ds.GetLayer()
                if feature["elev"] is not None
            ]

    ctx_ds = ogr.Open(os.path.join(root, "03_working", "CTX_buildings.gpkg"))
    confidences = [
        float(feature["confidence"])
        for feature in ctx_ds.GetLayer()
        if feature["confidence"] is not None
    ]

    with open(os.path.join(root, "04_analysis", "wind_summary.json"), encoding="utf-8") as handle:
        wind = json.load(handle)

    warped_dem = os.path.join(root, "04_analysis", "DEM_utm31.tif")
    dem_ds = gdal.Open(warped_dem) if os.path.exists(warped_dem) else None
    dem_res = float(dem_ds.GetGeoTransform()[1]) if dem_ds is not None else None
    dem_stats = {
        "dem_cols": 0, "dem_rows": 0, "dem_cells": 0, "dem_valid_cells": 0,
        "dem_valid_fraction": 0.0, "dem_valid_area_m2": 0.0,
        "dem_extent_w_m": 0.0, "dem_extent_h_m": 0.0,
    }
    if dem_ds is not None:
        dem_array = dem_ds.ReadAsArray().astype(float)
        dem_nodata = dem_ds.GetRasterBand(1).GetNoDataValue()
        if dem_nodata is not None:
            dem_array = np.where(dem_array == dem_nodata, np.nan, dem_array)
        dem_valid = np.isfinite(dem_array)
        dem_gt = dem_ds.GetGeoTransform()
        dem_stats = {
            "dem_cols": int(dem_ds.RasterXSize),
            "dem_rows": int(dem_ds.RasterYSize),
            "dem_cells": int(dem_array.size),
            "dem_valid_cells": int(dem_valid.sum()),
            "dem_valid_fraction": float(dem_valid.mean()) if dem_array.size else 0.0,
            "dem_valid_area_m2": float(dem_valid.sum() * abs(dem_gt[1] * dem_gt[5])),
            "dem_extent_w_m": float(dem_ds.RasterXSize * abs(dem_gt[1])),
            "dem_extent_h_m": float(dem_ds.RasterYSize * abs(dem_gt[5])),
        }
    dem_valid_pct = dem_stats["dem_valid_fraction"] * 100.0
    dem_extent_w = dem_stats["dem_extent_w_m"]
    dem_extent_h = dem_stats["dem_extent_h_m"]
    dem_cols = dem_stats["dem_cols"]
    dem_rows = dem_stats["dem_rows"]
    # Optional sidecar written by the input builder: how many DEM cells were
    # filled from the nearest sample because linear interpolation had no support.
    dem_meta = {}
    dem_meta_path = os.path.splitext(analysis.get("dem_tif") or "")[0] + "_meta.json"
    if analysis.get("dem_tif") and os.path.exists(dem_meta_path):
        try:
            with open(dem_meta_path, encoding="utf-8") as handle:
                dem_meta = json.load(handle) or {}
        except (OSError, ValueError):
            dem_meta = {}
    dem_filled_cells = dem_meta.get("nodata_filled_cells")
    dem_filled_pct = dem_meta.get("nodata_filled_pct")
    lat, lon = anchor_latlon(ax, ay, project["epsg"])
    years = f"{analysis['wind_start'][:4]}-{analysis['wind_end'][:4]}"

    field = cfg["field_evidence"]
    gap_labels = {
        "neighbour_storeys": "STOREY HEIGHTS / FLOOR COUNTS",
        "silt_line_m": "SILT LINES AND FLOOD LEVELS",
        "flood_level_m": "RECORDED FLOOD LEVELS",
        "borehole_water_level_m": "BOREHOLE STATIC WATER LEVEL",
        "noise_dba": "NOISE SURVEY",
        "tree_girth_m": "VEGETATION AND TREE GIRTH",
    }
    gaps = [gap_labels[key] for key, value in field.items() if value is None and key in gap_labels]
    gaps += ["ABSOLUTE SITE LEVELS", "PHONE GNSS FIX TO +/- 30 m",
             "STATUTORY SETBACK CONFIRMATION"]
    if survey.get("geometry_source") == "manual":
        gaps = [
            "BOUNDARY / FOOTPRINT FROM MAP OR TAPE, VERIFY" if has_footprint
            else "BOUNDARY FROM MAP TRACE, VERIFY ON SITE"
        ] + gaps
        if not has_footprint:
            gaps.append("PROPOSED BUILDING FOOTPRINT (NOT YET DEFINED)")
        if existing_items:
            gaps.append("EXISTING BUILDING OUTLINES FROM SATELLITE IMAGE")
        if zone_items:
            gaps.append("PLACEMENT ZONE EDGES FROM MAP TRACE")
        if not analysis.get("context_cell"):
            gaps.append("MAPPED NEIGHBOURING FOOTPRINTS (OPEN BUILDINGS CELL)")
    if analysis["contour_source_effective"] == "none":
        gaps.append("GROUND LEVELS AND CONTOURS")
    gaps.append("FINER-RESOLUTION DEM" if dem_res is not None else "TERRAIN / DEM COVERAGE")

    metrics = {
        "site_id": project["id"],
        "site_name": project["name"],
        "location": project["location"],
        "prefix": project["drawing_prefix"],
        "issue": project["issue"],
        "anchor_e": f"{ax:.2f}",
        "anchor_n": f"{ay:.2f}",
        "anchor_display": project.get("anchor_display") or f"{ax:.2f} E, {ay:.2f} N",
        "vertex_count": len(vertices),
        "frontage_m": frontage,
        "depth_m": depth,
        "plot_width_m": frontage,
        "plot_depth_m": depth,
        "extent_basis": "Axis-aligned extents: width east-west, depth north-south. Not a road frontage.",
        "plot_area_m2": plot_area,
        "footprint_w": footprint_w,
        "footprint_d": footprint_d,
        "footprint_area_m2": footprint_area,
        "footprint_coverage": (footprint_area / plot_area) if (footprint_area and plot_area) else None,
        "front_clearance_m": gaps_by_side.get("front", (None, None))[0],
        "west_clearance_m": gaps_by_side.get("west", (None, None))[0],
        "east_clearance_m": gaps_by_side.get("east", (None, None))[0],
        "rear_clearance_m": gaps_by_side.get("back", (None, None))[0],
        "gap_front_min_m": gaps_by_side.get("front", (None, None))[0],
        "gap_front_max_m": gaps_by_side.get("front", (None, None))[1],
        "gap_back_min_m": gaps_by_side.get("back", (None, None))[0],
        "gap_back_max_m": gaps_by_side.get("back", (None, None))[1],
        "gap_west_min_m": gaps_by_side.get("west", (None, None))[0],
        "gap_west_max_m": gaps_by_side.get("west", (None, None))[1],
        "gap_east_min_m": gaps_by_side.get("east", (None, None))[0],
        "gap_east_max_m": gaps_by_side.get("east", (None, None))[1],
        "has_footprint": has_footprint,
        "zone_count": len(zone_items),
        "zone_names": [f"{item['code']} {item['name']}".strip() for item in zone_items],
        "zone_areas": [item["area_m2"] for item in zone_items],
        "existing_count": len(existing_items),
        "existing_area_m2": existing_area,
        "existing_coverage": (existing_area / plot_area) if plot_area else 0.0,
        "existing_names": [item["name"] for item in existing_items],
        "open_area_m2": plot_area - existing_area,
        "contour_count": len(elevations),
        "contour_min": min(elevations) if elevations else 0,
        "contour_max": max(elevations) if elevations else 0,
        "contour_range_m": (max(elevations) - min(elevations)) if elevations else 0,
        "contour_interval_m": float(analysis["contour_interval_m"]),
        "contour_buffer_m": float(analysis["contour_buffer_m"]),
        "contour_extraction_radius_m": float(analysis["contour_extraction_radius_m"]),
        "contour_source": analysis["contour_source_effective"],
        "contour_dxf_name": (
            os.path.basename(analysis["contour_dxf"]) if analysis["contour_dxf"] else "not supplied"
        ),
        "context_count": len(confidences),
        "conf_min": min(confidences) if confidences else 0,
        "conf_max": max(confidences) if confidences else 0,
        "conf_mean": sum(confidences) / len(confidences) if confidences else 0,
        "context_buffer_m": float(analysis["context_buffer_m"]),
        "min_confidence": float(analysis["min_confidence"]),
        "cell_name": "Google Open Buildings v3",
        "boundary_layer": survey["boundary_layer"],
        "footprint_layer": survey["footprint_layer"],
        "dem_res_m": dem_res if dem_res is not None else 0,
        "dem_available": dem_res is not None,
        **dem_stats,
        "dem_valid_pct": dem_valid_pct,
        "dem_nodata_filled_cells": dem_filled_cells,
        "dem_nodata_filled_pct": dem_filled_pct,
        "dem_source_points": dem_meta.get("source_points"),
        "wind_hours": wind["hours"],
        "wind_mean": wind["mean_kmh"],
        "wind_mean_all": wind.get("mean_all_kmh", wind["mean_kmh"]),
        "wind_mean_note": wind.get("mean_note", "mean over non-calm hours (>= 1 km/h)"),
        "wind_calm": wind["calm_pct"],
        "wind_prevailing_deg": wind["prevailing_deg"],
        "wind_lat": f"{(wind['grid_lat'] if wind.get('grid_lat') is not None else lat):.4f}",
        "wind_lon": f"{(wind['grid_lon'] if wind.get('grid_lon') is not None else lon):.4f}",
        "anchor_lat": f"{lat:.4f}",
        "anchor_lon": f"{lon:.4f}",
        "wind_period": years,
        "street_extent_m": analysis["context_buffer_m"] * 0.3,
        "plot_extent_m": max(frontage, depth) * 1.4,
        "solar_exposure_available": dem_res is not None,
        "solar_move": (
            "Shade east and west glazing; confirm plot-scale shadows with a finer DEM."
            if dem_res is not None and dem_res >= 20.0
            else (
                "Shade east and west glazing; confirm plot-scale shadows on site."
                if dem_res is not None
                else "Shade east and west glazing from orientation; obtain a DEM before making any shadow claim."
            )
        ),
        "solar_note": (
            "Indicative shading only; no hours-of-sun claim."
            if dem_res is not None and dem_res >= 20.0
            else (
                "Indicative terrain; confirm levels on site."
                if dem_res is not None
                else "Terrain rasters not supplied; no hours-of-sun claim."
            )
        ),
        "water_move": (
            "Protect the low edge for drainage; confirm levels and water table before design."
            if dem_res is not None
            else "Reserve the low edge for drainage; survey levels and water table before design."
        ),
        "water_note": (
            "Survey levels and water table are required."
            if dem_res is not None
            else "DEM, survey levels and water table are required."
        ),
        "field_gap_count": len(gaps),
    }
    sectors = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
               "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]
    sector = sectors[int((metrics["wind_prevailing_deg"] + 11.25) // 22.5) % 16]
    metrics["wind_prevailing_label"] = sector
    metrics["wind_move"] = (
        f"Use the prevailing {sector} breeze for cross-ventilation; "
        "verify wind-driven rain and security before fixing openings."
    )
    metrics["prevailing_southwest"] = 180 <= metrics["wind_prevailing_deg"] <= 270
    metrics["neighbour_storeys"] = field.get("neighbour_storeys")
    manual = survey.get("geometry_source") == "manual"
    metrics["geometry_source"] = project.get("geometry_display") or (
        "MAP/TRACE OR TAPE" if manual else "MEASURED DXF"
    )
    metrics["boundary_status"] = "OBSERVED / UNVERIFIED" if manual else "MEASURED"
    metrics["evidence_tier"] = project.get("evidence_tier") or (
        "LOW INPUT - MAP + TAPE" if manual else "MEASURED SURVEY"
    )
    # Source-neutral words for the rulebook: the same rule must read truthfully
    # whether the boundary came from a measured DXF or from a map trace.
    metrics["geometry_source_manual"] = manual
    metrics["geometry_word"] = "Map-traced" if manual else "Measured"
    metrics["boundary_basis"] = (
        f"Map-traced boundary, unverified; {metrics['vertex_count']} vertices."
        if manual else
        f"Measured boundary layer {survey['boundary_layer']}; {metrics['vertex_count']} vertices."
    )
    # Optional note on which sides are measured and which are derived, printed
    # on the boundary and placement sheets when supplied in project.
    metrics["boundary_note"] = project.get("boundary_note") or ""
    metrics["zone_note"] = project.get("zone_note") or ""
    metrics["context_basis"] = (
        f"Open Buildings v3, confidence >= {metrics['min_confidence']:.2f}."
        if metrics["context_count"] else "No mapped context layer supplied."
    )
    obs_lines = []
    for key, value in cfg["observations"].items():
        if value in (None, ""):
            continue
        label = key.replace("_", " ").upper()
        wrapped = textwrap.wrap(str(value), width=52) or [""]
        obs_lines.append(f"{label}  {wrapped[0]}")
        obs_lines.extend(" " * (len(label) + 2) + extra for extra in wrapped[1:])
    metrics["observation_lines"] = obs_lines[:8]
    metrics["context_status"] = (
        "NOT SUPPLIED - OBSERVED CONTEXT ONLY"
        if not analysis.get("context_cell") else "DERIVED FROM OPEN BUILDINGS"
    )
    gap_lines = []
    for gap in gaps:
        gap_lines.extend(textwrap.wrap(gap, width=34) or [""])
    metrics["gap_panel"] = gap_lines + [
        "",
        f"ALL {len(gaps)} OPEN ITEMS ARE LISTED.",
        "Each is a survey, trace or DEM gap.",
        "No value is invented for any of them.",
    ]
    metrics["gap_count"] = len(gaps)

    interval = float(analysis["contour_interval_m"])
    buffer_m = float(analysis["contour_buffer_m"])
    radius_m = float(analysis["contour_extraction_radius_m"])
    if analysis["contour_source_effective"] == "dxf" and elevations:
        metrics["ground_levels_status"] = "SUPPLIED"
        metrics["contour_source_name"] = f"{metrics['contour_dxf_name']} (UTM31N)"
        metrics["contour_evidence"] = [
            f"{len(elevations)} contour segments at {interval:.0f} m interval.",
            f"Elevations {min(elevations):.0f}-{max(elevations):.0f} m from DXF Z.",
            f"Clipped to a {buffer_m:.0f} m plot buffer.",
            "Non-positive Z entities excluded.",
        ]
        ladder = [
            f"{level:>2d}  ----------------------"
            for level in range(int(max(elevations)), int(min(elevations)) - 1, -1)
        ][:12]
        metrics["contour_panel"] = ladder + ["", "No abrupt change across plot.",
                                              "No field level book was taken."]
        metrics["contour_register"] = (
            "One-metre contours",
            f"{len(elevations)} segments; elevations {min(elevations):.0f}-{max(elevations):.0f} m; "
            f"{buffer_m:.0f} m buffer",
            "DERIVED  /  absolute levels to be confirmed",
        )
    elif analysis["contour_source_effective"] == "dem" and elevations:
        metrics["ground_levels_status"] = "DEM-DERIVED"
        metrics["contour_source_name"] = "Warped DEM / GDAL contour extraction"
        metrics["contour_evidence"] = [
            f"{len(elevations)} contour segments at {interval:.0f} m interval.",
            f"Derived from the supplied {dem_res:.0f} m DEM.",
            f"Valid DEM extent {dem_extent_w:.0f} x {dem_extent_h:.0f} m,",
            f"{dem_valid_pct:.0f}% of grid cells with data.",
            (
                f"{dem_filled_pct:.0f}% of valid cells nearest-filled."
                if dem_filled_pct is not None else
                f"Contours clipped to a {buffer_m:.0f} m plot buffer."
            ),
        ]
        ladder = [
            f"{level:>2d}  ----------------------"
            for level in range(int(max(elevations)), int(min(elevations)) - 1, -1)
        ][:12]
        metrics["contour_panel"] = ladder + ["", "No abrupt change across plot.",
                                              "DEM-derived, not a level survey."]
        metrics["contour_register"] = (
            "DEM-derived contours",
            f"{len(elevations)} segments; elevations {min(elevations):.0f}-{max(elevations):.0f} m; "
            f"valid DEM {dem_extent_w:.0f} x {dem_extent_h:.0f} m",
            "INDICATIVE  /  absolute levels to be surveyed",
        )
    else:
        metrics["ground_levels_status"] = "NOT SUPPLIED"
        metrics["contour_source_name"] = "ground levels not supplied"
        metrics["contour_evidence"] = [
            "GROUND LEVELS NOT SUPPLIED.",
            "No contour DXF or DEM was provided.",
            "Contours were not inferred from",
            "brief text or assumed levels.",
        ]
        metrics["contour_panel"] = [
            "GROUND LEVELS NOT SUPPLIED",
            "",
            "REQUIRED BEFORE DESIGN",
            "  site level book",
            "  finished-floor datum",
            "  authority flood level",
            "  nearby benchmark",
            "",
            "No level is assumed here.",
            "Commission a level survey.",
        ]
        metrics["contour_register"] = (
            "Ground levels",
            "GROUND LEVELS NOT SUPPLIED; no DXF or DEM",
            "GAP  /  level survey required",
        )

    if project.get("contour_source_display"):
        metrics["contour_source_name"] = project["contour_source_display"]

    if dem_res is not None:
        coarse_dem = dem_res >= 20.0
        metrics["terrain_evidence"] = [
            "Four hillshades generated from",
            f"the {dem_res:.0f} m DEM at azimuth",
            "135/225, altitude 30/60 degrees.",
            f"DEM grid {dem_extent_w:.0f} x {dem_extent_h:.0f} m;",
            f"{dem_valid_pct:.0f}% of grid cells hold data.",
        ]
        if dem_filled_pct is not None:
            metrics["terrain_evidence"].append(f"{dem_filled_pct:.0f}% of valid cells nearest-filled.")
        metrics["terrain_panel"] = [
            f"DEM CELL SIZE      {dem_res:>5.0f} m",
            f"DEM GRID      {dem_cols:>3d} x {dem_rows:<3d} px",
            f"VALID CELLS   {dem_valid_pct:>3.0f} % of grid",
            "AZIMUTHS       135 / 225 deg",
            "ALTITUDES       30 / 60 deg",
            "",
            "INDICATIVE ONLY.",
            (
                "This raster is too coarse"
                if coarse_dem else
                "This grid is interpolated"
            ),
            (
                "for plot-scale shadow"
                if coarse_dem else
                "from supplied elevation"
            ),
            (
                "or hours-of-sun claims."
                if coarse_dem else
                "points, not a level survey."
            ),
            "",
            metrics["solar_note"],
        ]
        metrics["terrain_register"] = (
            "Terrain and drainage rasters",
            f"Hillshades, flow, slope and TWI on a {dem_res:.0f} m DEM; valid {dem_extent_w:.0f} x {dem_extent_h:.0f} m",
            "INDICATIVE  /  finer DEM required" if coarse_dem else "INDICATIVE  /  confirm with level survey",
        )
        metrics["terrain_source_name"] = project.get("contour_source_display") or "OpenTopography / supplied DEM"
        metrics["drainage_evidence"] = [
            "D8 steepest-descent flow",
            f"accumulation on the {dem_res:.0f} m DEM.",
            f"DEM grid {dem_extent_w:.0f} x {dem_extent_h:.0f} m;",
            f"{dem_valid_pct:.0f}% of grid cells hold data.",
            "Cells outside the DEM are not routed.",
        ]
        if dem_filled_pct is not None:
            metrics["drainage_evidence"].append(f"{dem_filled_pct:.0f}% of valid cells nearest-filled.")
        metrics["drainage_panel"] = [
            f"DEM CELL SIZE      {dem_res:>5.0f} m",
            f"DEM GRID      {dem_cols:>3d} x {dem_rows:<3d} px",
            f"VALID CELLS   {dem_valid_pct:>3.0f} % of grid",
            "ROUTING           D8 single flow",
            "",
            "INDICATIVE ONLY.",
            "No pipe, gully or flood level",
            "was observed or supplied.",
            "Confirm with a drainage survey.",
        ]
    else:
        metrics["terrain_evidence"] = [
            "TERRAIN RASTERS NOT SUPPLIED.",
            "No DEM was provided for",
            "hillshades or flow routing.",
            "No terrain claim is made.",
        ]
        metrics["terrain_panel"] = [
            "DEM NOT SUPPLIED",
            "",
            "REQUIRED BEFORE DESIGN",
            "  finer terrain model",
            "  site level book",
            "  drainage survey",
            "",
            "No shadow or flow claim",
            "is made from assumption.",
        ]
        metrics["terrain_register"] = (
            "Terrain and drainage rasters",
            "DEM NOT SUPPLIED; hillshades and flow rasters omitted",
            "GAP  /  finer DEM required",
        )
        metrics["terrain_source_name"] = "terrain rasters not supplied"
        metrics["drainage_evidence"] = list(metrics["terrain_evidence"])
        metrics["drainage_panel"] = list(metrics["terrain_panel"])
    return metrics


def load_rules(path):
    if not path or not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as handle:
        return yaml.safe_load(handle) or []


def load_heuristic_library(path):
    if not path or not os.path.exists(path):
        return {"meta": {}, "entries": []}
    with open(path, encoding="utf-8") as handle:
        doc = yaml.safe_load(handle) or {}
    if isinstance(doc, list):
        return {"meta": {}, "entries": doc}
    return {
        "meta": doc.get("meta") or {},
        "entries": doc.get("entries") or [],
    }


def matches(conditions, metrics):
    for condition in conditions.get("all", []):
        metric, op, expected = condition["metric"], condition["op"], condition.get("value")
        actual = metrics.get(metric)
        if op == "<" and not (actual is not None and actual < expected):
            return False
        if op == "<=" and not (actual is not None and actual <= expected):
            return False
        if op == ">" and not (actual is not None and actual > expected):
            return False
        if op == ">=" and not (actual is not None and actual >= expected):
            return False
        if op == "==" and actual != expected:
            return False
        if op == "!=" and actual == expected:
            return False
    return True


def synthesize(cfg, metrics, root):
    rules = load_rules(cfg["rules"]["general"]) + load_rules(cfg["rules"]["regulatory"])
    library = load_heuristic_library(cfg["rules"].get("heuristics"))
    active_rules = [
        rule for rule in rules
        if str(rule.get("status", "active")).lower() != "catalogue"
        and rule.get("enabled", True) is not False
    ]
    matched = []
    for rule in active_rules:
        if matches(rule.get("when", {}), metrics):
            item = dict(rule)
            item["priority"] = int(item.get("priority", 0))
            matched.append(item)

    selected = {}
    for kind in ("constraint", "opportunity"):
        pool = [r for r in matched if r["kind"] == kind]
        pool.sort(key=lambda r: (-r["priority"], r["id"]))
        selected[kind] = pool[:5]
        assert len(selected[kind]) == 5, f"rulebook matched only {len(pool)} {kind} rules"

    rows = []
    positions = {}
    # Numbered badges sit inside the plot. The generic edge offsets assume a
    # rectangular plot; where they fall outside an irregular boundary the
    # badge is moved to the nearest interior point.
    with open(os.path.join(root, "05_survey", "plot_vertices.csv"), encoding="utf-8") as handle:
        plot_ring = [(float(r["x_m"]), float(r["y_m"])) for r in csv.DictReader(handle)]
    from shapely.geometry import Point, Polygon
    from shapely.ops import nearest_points

    plot_poly = Polygon(plot_ring)
    if not plot_poly.is_valid:
        plot_poly = plot_poly.buffer(0)
    plot_centre = plot_poly.representative_point()
    exterior = plot_poly.exterior
    # Badge radius in ground metres at the tightest printed scale (sheet 01,
    # panel C). run.py sets badge_radius_m from the view extent; the fallback
    # keeps the inset positive for direct callers.
    badge_radius = float(metrics.get("badge_radius_m") or 6.0)
    inset = badge_radius * 1.15

    def inward_point(candidate, distance):
        """Move a point perpendicular to its nearest boundary edge, inward."""
        coords = list(exterior.coords)
        best = None
        for (x1, y1), (x2, y2) in zip(coords[:-1], coords[1:]):
            dx, dy = x2 - x1, y2 - y1
            length2 = dx * dx + dy * dy
            if length2 <= 0:
                continue
            t = ((candidate.x - x1) * dx + (candidate.y - y1) * dy) / length2
            t = max(0.0, min(1.0, t))
            px, py = x1 + t * dx, y1 + t * dy
            d2 = (candidate.x - px) ** 2 + (candidate.y - py) ** 2
            if best is None or d2 < best[0]:
                best = (d2, px, py, x1, y1, x2, y2)
        if best is None:
            return candidate
        _, px, py, x1, y1, x2, y2 = best
        dx, dy = x2 - x1, y2 - y1
        length = (dx * dx + dy * dy) ** 0.5 or 1.0
        nx, ny = -dy / length, dx / length
        if not plot_poly.contains(Point(px + nx * 0.5, py + ny * 0.5)):
            nx, ny = -nx, -ny
        return Point(px + nx * distance, py + ny * distance)

    for offset, kind in enumerate(("constraint", "opportunity")):
        for index, rule in enumerate(selected[kind], 1):
            point_id = offset * 5 + index
            fmt = lambda text: str(text).format(**metrics)
            rows.append({
                "id": str(point_id),
                "kind": kind,
                "finding": fmt(rule.get("found") or rule["finding"]),
                "evidence": fmt(rule.get("check") or rule.get("evidence") or ""),
                "design_move": fmt(rule.get("move") or rule["response"]),
                "sheet": "09" if kind == "constraint" else "10",
            })
            local_x = 0.8 if kind == "constraint" else max(metrics["frontage_m"] - 0.8, 0.8)
            local_y = -1.2 - (index - 1) * (metrics["depth_m"] - 2.4) / 4
            candidate = Point(local_x, local_y)
            if not plot_poly.contains(candidate) or exterior.distance(candidate) < inset:
                candidate = inward_point(candidate, inset)
            if not plot_poly.contains(candidate) or exterior.distance(candidate) < inset * 0.98:
                edge = nearest_points(exterior, candidate)[0]
                dx, dy = plot_centre.x - edge.x, plot_centre.y - edge.y
                length = (dx * dx + dy * dy) ** 0.5 or 1.0
                candidate = Point(edge.x + dx / length * inset, edge.y + dy / length * inset)
            local_x, local_y = candidate.x, candidate.y
            positions[point_id] = (round(local_x, 2), round(local_y, 2))

    with open(os.path.join(root, "01_field", "matrix.csv"), "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["id", "kind", "finding", "evidence", "design_move", "sheet"])
        writer.writeheader()
        writer.writerows(rows)

    def wrap(text, width):
        words = str(text).split()
        lines, current = [], ""
        for word in words:
            trial = f"{current} {word}".strip()
            if len(trial) <= width:
                current = trial
            else:
                if current:
                    lines.append(current)
                current = word
        if current:
            lines.append(current)
        return lines or [""]

    for kind in ("constraint", "opportunity"):
        chosen = selected[kind]
        # Format the finding before wrapping, otherwise raw {metric} braces
        # leak onto the sheet panels. Long findings wrap onto a continuation
        # line instead of being cut off mid-word.
        formatted = [str(r.get("found") or r["finding"]).format(**metrics) for r in chosen]
        evidence_lines = []
        for text in formatted:
            evidence_lines.extend(wrap(text, 96))
        metrics[f"{kind}_evidence"] = evidence_lines[:12]
        panel_lines = []
        for index, text in enumerate(formatted, 1):
            wrapped = wrap(text, 84)
            number = index if kind == "constraint" else index + 5
            panel_lines.append(f"{number:02d}  {wrapped[0]}")
            panel_lines.extend("    " + extra for extra in wrapped[1:])
        metrics[f"{kind}_panel"] = panel_lines + ["", "See Design Response", "Schedule."]
    sources = sorted({rule.get("source", "general_design_heuristics") for rule in selected["constraint"] + selected["opportunity"]})
    labels = [source.replace("_", " ").upper() for source in sources]
    labels = ["GENERAL DESIGN HEURISTICS LIBRARY" if label == "GENERAL DESIGN HEURISTICS" else label for label in labels]
    metrics["rule_source_note"] = "MOVES FROM " + ", ".join(labels)
    metrics["heuristic_library_count"] = len(library["entries"])
    metrics["heuristic_active_count"] = len(active_rules)
    metrics["heuristic_library_version"] = str(library["meta"].get("version", "unversioned"))
    metrics["heuristic_categories"] = sorted({
        str(entry.get("category", "uncategorised")) for entry in library["entries"]
    })

    metrics["positions"] = positions
    with open(os.path.join(root, "01_field", "metrics.json"), "w", encoding="utf-8") as handle:
        json.dump(metrics, handle, indent=2, default=str)
    print(
        "SYNTHESIS: 10 responses from", len(active_rules),
        "active rules in a", len(library["entries"]), "entry library",
        flush=True,
    )
    return metrics, positions

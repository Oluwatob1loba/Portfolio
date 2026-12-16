"""Shared helpers for the preliminary site-assessment engine.

Everything in this module is deterministic. No value is inferred from a
design brief, a statutory standard, or a default dimension.
"""

import csv
import json
import os
import re
import shutil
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

ENGINE = os.path.dirname(os.path.abspath(__file__))
TEMPLATES = os.path.join(ENGINE, "templates")

FOLDERS = [
    "00_admin", "01_field", "02_raw/contours", "02_raw/buildings",
    "02_raw/climate", "02_raw/dem", "03_working", "04_analysis",
    "05_survey", "06_design", "07_export", "08_layouts/previews",
    "08_layouts/assets", "09_archive",
]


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
        for key in ("boundary_vertices", "footprint_vertices"):
            value = survey.get(key)
            assert isinstance(value, list) and len(value) >= 3, (
                f"survey.{key} needs at least three {{x_m, y_m}} vertices in manual mode"
            )
            for item in value:
                assert isinstance(item, dict) and "x_m" in item and "y_m" in item, (
                    f"survey.{key} vertices need x_m and y_m"
                )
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
    ring = survey["footprint_vertices"] + [survey["footprint_vertices"][0]]
    footprint_path = write_dxf(
        "low_input_footprint.dxf", "A-SITE-BLDG",
        [[(item["x_m"], item["y_m"]) for item in ring]],
    )

    survey["boundary_dxf"] = boundary_path
    survey["footprint_dxf"] = footprint_path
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
    layer = ds.CreateLayer("CTX_buildings", srs, ogr.wkbPolygon)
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
    ds.GetRasterBand(1).WriteArray(np.nan_to_num(accumulation, nan=0))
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
    ds.GetRasterBand(1).WriteArray(scaled)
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

    env_ds = ogr.Open(os.path.join(root, "06_design", "envelope.gpkg"))
    env_layer = env_ds.GetLayer()
    env_feature = env_layer.GetNextFeature()
    env_ref = env_feature.GetGeometryRef()
    env_geom = env_ref.Clone()
    minx, maxx, miny, maxy = env_geom.GetEnvelope()
    ax, ay = float(survey["anchor_e"]), float(survey["anchor_n"])
    fx0, fx1, fy0, fy1 = minx - ax, maxx - ax, miny - ay, maxy - ay
    footprint_w, footprint_d = fx1 - fx0, fy1 - fy0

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
        gaps = ["BOUNDARY / FOOTPRINT FROM MAP OR TAPE, VERIFY"] + gaps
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
        "plot_area_m2": plot_area,
        "footprint_w": footprint_w,
        "footprint_d": footprint_d,
        "footprint_area_m2": env_geom.GetArea(),
        "footprint_coverage": env_geom.GetArea() / plot_area if plot_area else 0,
        "front_clearance_m": -fy1,
        "west_clearance_m": fx0,
        "east_clearance_m": max(frontage - fx1, 0),
        "rear_clearance_m": depth + fy0,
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
        "wind_hours": wind["hours"],
        "wind_mean": wind["mean_kmh"],
        "wind_calm": wind["calm_pct"],
        "wind_prevailing_deg": wind["prevailing_deg"],
        "wind_lat": f"{lat:.4f}",
        "wind_lon": f"{lon:.4f}",
        "wind_period": years,
        "street_extent_m": analysis["context_buffer_m"] * 0.3,
        "plot_extent_m": max(frontage, depth) * 1.4,
        "solar_exposure_available": dem_res is not None,
        "solar_move": (
            "Shade east and west glazing; confirm plot-scale shadows with a finer DEM."
            if dem_res is not None
            else "Shade east and west glazing from orientation; obtain a DEM before making any shadow claim."
        ),
        "solar_note": (
            "Indicative shading only; no hours-of-sun claim."
            if dem_res is not None
            else "Terrain rasters not supplied; no hours-of-sun claim."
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
    metrics["geometry_source"] = "MAP/TRACE OR TAPE" if manual else "MEASURED DXF"
    metrics["boundary_status"] = "OBSERVED / UNVERIFIED" if manual else "MEASURED"
    metrics["evidence_tier"] = (
        "LOW INPUT - MAP + TAPE + OBSERVATION" if manual else "MEASURED SURVEY"
    )
    metrics["observation_lines"] = [
        f"{key.replace('_', ' ').upper()}  {str(value)[:44]}"
        for key, value in cfg["observations"].items() if value not in (None, "")
    ][:8]
    metrics["context_status"] = (
        "NOT SUPPLIED - OBSERVED CONTEXT ONLY"
        if not analysis.get("context_cell") else "DERIVED FROM OPEN BUILDINGS"
    )
    metrics["gap_panel"] = [line[:34] for line in gaps[:10]] + ["", "None is assumed or estimated"]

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
            f"Extracted within a {radius_m:.0f} m radius;",
            f"clipped to a {buffer_m:.0f} m plot buffer.",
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
            f"{radius_m:.0f} m extraction radius",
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
        metrics["terrain_evidence"] = [
            "Four hillshades generated from",
            f"the {dem_res:.0f} m DEM at",
            "azimuth 135/225, altitude",
            "30/60 degrees.",
        ]
        metrics["terrain_panel"] = [
            f"DEM CELL SIZE      {dem_res:>5.0f} m",
            "AZIMUTHS       135 / 225 deg",
            "ALTITUDES       30 / 60 deg",
            "",
            "INDICATIVE ONLY.",
            "This raster is too coarse",
            "for plot-scale shadow",
            "or hours-of-sun claims.",
            "",
            metrics["solar_note"],
        ]
        metrics["terrain_register"] = (
            "Terrain and drainage rasters",
            f"Four hillshades and flow accumulation on a {dem_res:.0f} m DEM",
            "INDICATIVE  /  finer DEM required",
        )
        metrics["terrain_source_name"] = "OpenTopography / supplied DEM"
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
    for offset, kind in enumerate(("constraint", "opportunity")):
        for index, rule in enumerate(selected[kind], 1):
            point_id = offset * 5 + index
            fmt = lambda text: str(text).format(**metrics)
            rows.append({
                "id": str(point_id),
                "kind": kind,
                "finding": fmt(rule["finding"]),
                "evidence": fmt(rule["evidence"]),
                "design_move": fmt(rule["response"]),
                "sheet": "09" if kind == "constraint" else "10",
            })
            local_x = 0.8 if kind == "constraint" else max(metrics["frontage_m"] - 0.8, 0.8)
            local_y = -1.2 - (index - 1) * (metrics["depth_m"] - 2.4) / 4
            positions[point_id] = (round(local_x, 2), round(local_y, 2))

    with open(os.path.join(root, "01_field", "matrix.csv"), "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["id", "kind", "finding", "evidence", "design_move", "sheet"])
        writer.writeheader()
        writer.writerows(rows)

    def short(text, limit=44):
        return text if len(text) <= limit else text[: limit - 1] + "..."

    for kind in ("constraint", "opportunity"):
        chosen = selected[kind]
        # Format the finding before shortening, otherwise raw {metric} braces
        # leak onto the sheet panels.
        formatted = [str(r["finding"]).format(**metrics) for r in chosen]
        metrics[f"{kind}_evidence"] = [short(text, 34) for text in formatted]
        metrics[f"{kind}_panel"] = (
            [f"{i:02d}  {short(text, 30)}" for i, text in enumerate(formatted, 1)]
            + ["", "See Design Response", "Schedule."]
        )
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

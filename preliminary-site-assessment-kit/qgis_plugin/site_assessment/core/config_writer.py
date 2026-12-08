"""Write the plugin's collected fields as a portable site.yml."""

import os

import yaml


def _number(value, default=0.0):
    text = str(value or "").strip()
    return float(text) if text else default


def build_config(fields, engine_root=None):
    project = {
        "id": str(fields.get("project_id") or "EXAMPLE-SITE").strip(),
        "name": str(fields.get("project_name") or "EXAMPLE RESIDENTIAL SITE").strip(),
        "location": str(fields.get("location") or "LOCATION WITHHELD").strip(),
        "drawing_prefix": str(fields.get("drawing_prefix") or "PSA").strip(),
        "issue": str(fields.get("issue") or "P01").strip(),
        "status": "PRELIMINARY",
        "epsg": int(_number(fields.get("epsg"), 32631)),
    }
    for key, source in (
        ("anchor_display", "anchor_display"),
        ("wind_grid_display", "wind_grid_display"),
        ("site_line", "site_line"),
        ("boundary_source_display", "boundary_source_display"),
        ("contour_source_display", "contour_source_display"),
    ):
        value = str(fields.get(source) or "").strip()
        if value:
            project[key] = value

    mode = str(fields.get("contour_mode") or "auto").strip().lower()
    contour_dxf = str(fields.get("contour_dxf") or "").strip() or None
    dem_tif = str(fields.get("dem_tif") or "").strip() or None

    rules = {
        "general": "rules/general.yml",
        "heuristics": "rules/heuristics_library.yml",
        "regulatory": "rules/local_regulatory.yml",
    }
    if engine_root:
        rules = {key: os.path.join(engine_root, value) for key, value in rules.items()}

    return {
        "project": project,
        "survey": {
            "anchor_e": _number(fields.get("anchor_e")),
            "anchor_n": _number(fields.get("anchor_n")),
            "boundary_dxf": str(fields.get("boundary_dxf") or "").strip(),
            "boundary_layer": str(fields.get("boundary_layer") or "A-SITE-BNDY").strip(),
            "footprint_layer": str(fields.get("footprint_layer") or "A-SITE-BLDG").strip(),
            "drawing_units_per_metre": _number(fields.get("units_per_m"), 100),
            "local_origin_x": _number(fields.get("local_origin_x")),
            "local_origin_y": _number(fields.get("local_origin_y")),
        },
        "analysis": {
            "context_cell": str(fields.get("context_cell") or "").strip(),
            "context_buffer_m": 250,
            "min_confidence": 0.75,
            "contour_source": mode,
            "contour_dxf": contour_dxf,
            "contour_extraction_radius_m": _number(fields.get("contour_radius"), 1000),
            "contour_buffer_m": 60,
            "contour_interval_m": 1,
            "dem_tif": dem_tif,
            "flow_raster_source": str(fields.get("flow_raster_source") or "").strip() or None,
            "wind_json": str(fields.get("wind_json") or "").strip() or None,
            "wind_start": str(fields.get("wind_start") or "2015-01-01").strip(),
            "wind_end": str(fields.get("wind_end") or "2025-12-31").strip(),
            "wind_timezone": str(fields.get("wind_timezone") or "Etc/UTC").strip(),
        },
        "environment": {
            "qgis_prefix": str(fields.get("qgis_prefix") or r"C:\OSGeo4W\apps\qgis").strip(),
            "grass_bin": str(fields.get("grass_bin") or "").strip() or None,
        },
        "field_evidence": {
            "neighbour_storeys": None,
            "silt_line_m": None,
            "flood_level_m": None,
            "borehole_water_level_m": None,
            "noise_dba": None,
            "tree_girth_m": None,
        },
        "outputs": {"root": str(fields.get("output_dir") or "outputs/example_site").strip()},
        "rules": rules,
    }


def write_config(fields, path, engine_root=None):
    config = build_config(fields, engine_root=engine_root)
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        yaml.safe_dump(config, handle, sort_keys=False, allow_unicode=True)
    return path

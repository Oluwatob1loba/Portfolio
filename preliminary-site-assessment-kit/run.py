"""Run a complete preliminary site assessment from site.yml.

Usage:
    python run.py site.yml

Runs under the OSGeo4W Python (QGIS, GDAL, PyYAML, matplotlib, pypdf).
Every intermediate product is written to outputs.root; the source workspace
is never modified.
"""

import csv
import json
import os
import sys
import urllib.request

import engine
from osgeo import gdal

HERE = engine.ENGINE


def configure_environment(cfg):
    """QGIS-specific variables only. PATH is left to the launcher.

    Rebuilding PATH here breaks Qt DLL resolution on Windows, so run.bat
    (or the caller) must put QGIS and OSGeo4W bin folders on PATH first.
    """
    prefix = (cfg["environment"].get("qgis_prefix") or r"C:\OSGeo4W\apps\qgis").replace("\\", "/")
    apps = os.path.dirname(prefix)
    current = os.environ.get("GDAL_DATA")
    if not current or not os.path.exists(os.path.join(current, "header.dxf")):
        for candidate in (
            os.path.join(apps, "gdal", "share", "gdal"),
            os.path.join(apps, "share", "gdal"),
        ):
            if os.path.exists(os.path.join(candidate, "header.dxf")):
                os.environ["GDAL_DATA"] = candidate
                break
    os.environ["QGIS_PREFIX_PATH"] = prefix
    python_path = os.path.join(prefix, "python").replace("\\", "/")
    os.environ["PYTHONPATH"] = python_path
    os.environ["QT_PLUGIN_PATH"] = ";".join([
        os.path.join(prefix, "qtplugins").replace("\\", "/"),
        os.path.join(apps, "qt5", "plugins").replace("\\", "/"),
    ])
    os.environ["QT_QPA_PLATFORM"] = "offscreen"


def fetch_wind(cfg, root):
    analysis = cfg["analysis"]
    if analysis.get("wind_json"):
        return analysis["wind_json"]
    lat, lon = engine.anchor_latlon(
        cfg["survey"]["anchor_e"], cfg["survey"]["anchor_n"], cfg["project"]["epsg"]
    )
    url = (
        "https://archive-api.open-meteo.com/v1/archive"
        f"?latitude={lat:.6f}&longitude={lon:.6f}"
        f"&start_date={analysis['wind_start']}&end_date={analysis['wind_end']}"
        "&hourly=wind_speed_10m,wind_direction_10m"
        f"&timezone={analysis['wind_timezone'].replace('/', '%2F')}"
    )
    target = os.path.join(root, "02_raw", "climate", "wind_archive.json")
    print("FETCH: Open-Meteo archive", flush=True)
    # OSGeo4W's default trust store can point at a build path that does not
    # exist on this machine. Prefer the certifi bundle when it is installed;
    # fall back to the system store. Verification is never disabled.
    import ssl
    try:
        import certifi
        context = ssl.create_default_context(cafile=certifi.where())
    except Exception:
        context = ssl.create_default_context()
    try:
        with urllib.request.urlopen(url, timeout=120, context=context) as response:
            payload = response.read()
    except Exception as exc:
        raise RuntimeError(
            "Open-Meteo archive fetch failed with certificate verification on: "
            f"{exc}. Save an archive response and set analysis.wind_json to run offline."
        ) from exc
    with open(target, "wb") as handle:
        handle.write(payload)
    analysis["wind_json"] = target
    return target


def merge_pdfs(root, prefix):
    from pypdf import PdfReader, PdfWriter

    layouts = os.path.join(root, "08_layouts")
    writer = PdfWriter()
    for number in range(1, 13):
        path = os.path.join(layouts, f"sheet_{number:02d}.pdf")
        reader = PdfReader(path)
        assert len(reader.pages) == 1, f"{path} has {len(reader.pages)} pages"
        box = reader.pages[0].mediabox
        width_mm, height_mm = float(box.width) / 72 * 25.4, float(box.height) / 72 * 25.4
        assert abs(width_mm - 594) < 2 and abs(height_mm - 420) < 2, (
            f"{path} is {width_mm:.1f} x {height_mm:.1f} mm"
        )
        text = " ".join((reader.pages[0].extract_text() or "").split())
        assert "SHEET" in text and "PRELIMINARY" in text, f"{path} has no readable title block"
        writer.add_page(reader.pages[0])
        print(f"SHEET {number:02d}  {width_mm:.1f} x {height_mm:.1f} mm  text={len(text)}", flush=True)
    merged = os.path.join(layouts, f"{prefix}_sheets_01-12.pdf")
    with open(merged, "wb") as handle:
        writer.write(handle)
    print("MERGED:", merged, "PAGES:", len(PdfReader(merged).pages), flush=True)
    return merged


def main():
    config_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "site.yml")
    cfg = engine.load_config(config_path)
    configure_environment(cfg)
    root = engine.prepare_run(cfg)
    cfg = engine.ensure_low_input_inputs(cfg, root)
    if not cfg["analysis"].get("context_cell"):
        engine.ensure_context_layer(root)
        print("CONTEXT: no Open Buildings cell; observed context only", flush=True)
    print("OUTPUT:", root, flush=True)

    survey, analysis, project = cfg["survey"], cfg["analysis"], cfg["project"]
    wind_json = fetch_wind(cfg, root)
    lat, lon = engine.anchor_latlon(survey["anchor_e"], survey["anchor_n"], project["epsg"])
    degrees_margin = (analysis["context_buffer_m"] + 100) / 111000.0
    years = f"{analysis['wind_start'][:4]}-{analysis['wind_end'][:4]}"

    wind_lat, wind_lon = f"{lat:.4f}", f"{lon:.4f}"
    if analysis["contour_source_effective"] == "dxf" and analysis["contour_dxf"]:
        default_contour_label = os.path.basename(analysis["contour_dxf"]) + " (UTM31N)"
    elif analysis["contour_source_effective"] == "dem":
        default_contour_label = "DEM-derived contours (UTM31N)"
    else:
        default_contour_label = "GROUND LEVELS NOT SUPPLIED"

    tokens = {
        "QGIS_PREFIX": cfg["environment"].get("qgis_prefix") or r"C:\OSGeo4W\apps\qgis",
        "BOUNDARY_DXF": survey["boundary_dxf"],
        "FOOTPRINT_DXF": survey.get("footprint_dxf") or "",
        "ZONES_DXF": survey.get("zones_dxf") or "",
        "EXISTING_DXF": survey.get("existing_dxf") or "",
        "ZONE_META": repr([
            (zone.get("code") or "", zone.get("name") or "") for zone in survey.get("zones") or []
        ]),
        "EXISTING_META": repr([
            building.get("name") or "" for building in survey.get("existing_buildings") or []
        ]),
        "ISSUE": project.get("issue") or "P01",
        "ISSUE_DATE": project.get("date_display") or "28 NOV 2026",
        "ISSUE_LINE": project.get("issue_line") or "FIRST LOOK, MADE BEFORE A SURVEY",
        "BOUNDARY_LAYER": survey["boundary_layer"],
        "MANUAL_GEOMETRY": "1" if survey["geometry_source"] == "manual" else "0",
        "BOUNDARY_SOURCE_LABEL": project.get("boundary_source_display")
        or (
            "MAP TRACE / TAPE - UNVERIFIED"
            if survey["geometry_source"] == "manual"
            else os.path.basename(survey["boundary_dxf"])
        ),
        "CONTOUR_DXF": analysis["contour_dxf"] or "",
        "CONTOUR_SOURCE": analysis["contour_source_effective"],
        "CONTOUR_LABEL": project.get("contour_source_display") or default_contour_label,
        "CONTOUR_EXTRACTION_RADIUS_M": analysis["contour_extraction_radius_m"],
        "CONTOUR_INTERVAL_M": analysis["contour_interval_m"],
        "WARPED_DEM": os.path.join(root, "04_analysis", "DEM_utm31.tif"),
        "CONTEXT_CELL": analysis["context_cell"],
        "WIND_JSON": wind_json,
        "ANCHOR_E": survey["anchor_e"],
        "ANCHOR_N": survey["anchor_n"],
        "ANCHOR_DISPLAY": project.get("anchor_display")
        or f"{survey['anchor_e']} E, {survey['anchor_n']} N",
        "WIND_GRID_DISPLAY": project.get("wind_grid_display")
        or f"grid point {wind_lat} N, {wind_lon} E",
        "LOCAL_ORIGIN_X": survey["local_origin_x"],
        "LOCAL_ORIGIN_Y": survey["local_origin_y"],
        "UNITS_PER_M": survey["drawing_units_per_metre"],
        "FOOTPRINT_LAYER": survey["footprint_layer"],
        "FOOTPRINT_RULE": f"measured footprint from {survey['footprint_layer']}",
        "CONTOUR_BUFFER_M": analysis["contour_buffer_m"],
        "CONTEXT_BUFFER_M": analysis["context_buffer_m"],
        "MIN_CONFIDENCE": analysis["min_confidence"],
        "LAT_CENTRE": f"{lat:.6f}",
        "LON_CENTRE": f"{lon:.6f}",
        "DEG_MARGIN": f"{degrees_margin:.6f}",
        "SITE_NAME": project["name"],
        "SITE_LINE": project.get("site_line") or f"SITE     {project['location']}",
        "WIND_PERIOD": years,
        "WIND_LAT": wind_lat,
        "WIND_LON": wind_lon,
        "PREFIX": project["drawing_prefix"],
        "MAP_CX": 0,
        "MAP_CY": 0,
        "POSITIONS": "{}",
        "METRICS": "{}",
        "BOARD_KICKER": f"{project['name']}  /  {project['location']}  /  PRELIMINARY SITE ANALYSIS",
    }

    core = [
        "build_taped_plot.py", "build_envelope.py", "build_contours.py",
        "build_wind_analysis.py",
    ]
    if cfg["analysis"].get("context_cell"):
        core.append("filter_open_buildings.py")
    for name in core:
        engine.render(name + ".tpl", tokens, os.path.join(root, "03_working", name))

    for name in ("build_taped_plot.py", "build_envelope.py"):
        engine.run_script(name, root)

    engine.build_terrain(cfg, root)
    engine.run_script("build_contours.py", root)
    if cfg["analysis"].get("context_cell"):
        engine.run_script("filter_open_buildings.py", root)
    engine.run_script("build_wind_analysis.py", root)

    # Diagnostics run before the sheets are built so the sheet key-figure
    # cards can quote the same numbers as the atlas.
    geo_cfg = (cfg["analysis"].get("geo") or {})
    geo_metrics = None
    if geo_cfg.get("enabled", True) is not False:
        import geo_runner

        geo_metrics = geo_runner.run_geo_analysis(cfg, root)

    metrics = engine.collect_metrics(cfg, root)
    if geo_metrics is not None:
        metrics["geo"] = geo_metrics

    # The public kit ships only the book templates, so book mode is the only
    # mode there. The working engine keeps the legacy sheet mode available.
    book_only = not os.path.exists(os.path.join(HERE, "templates", "build_all_qgis.py.tpl"))
    if "--book" in sys.argv or book_only:
        import book_data

        data = book_data.build_book_data(cfg, metrics, geo_metrics, root)
        out_path = os.path.join(root, "01_field", "book_data.json")
        with open(out_path, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2, ensure_ascii=False)
        print("BOOK DATA:", out_path, "issues:", len(data["issues"]),
              "conflicts:", data["context_conflicts"], flush=True)
        if "--book-pdf" in sys.argv or book_only:
            import book.book as book_module

            pdf_path = book_module.build_book(data, os.path.join(root, "08_layouts", "book.pdf"))
            print("BOOK PDF:", pdf_path, flush=True)
        return

    # View extents scale with the plot so the same twelve sheets frame a
    # 9 m plot or a 4 ha compound. Values are metres of map height.
    plot_extent = metrics["plot_extent_m"]
    # A finer DEM is the subject of the terrain sheets, so their view is
    # enlarged to frame the DEM extent when it is wider than the plot.
    terrain_view = 0.0
    dem_res = metrics.get("dem_res_m") or 0.0
    if 0 < dem_res < 20.0:
        try:
            dem_ds = gdal.Open(os.path.join(root, "04_analysis", "DEM_utm31.tif"))
            dem_gt = dem_ds.GetGeoTransform()
            dem_h = dem_ds.RasterYSize * abs(dem_gt[5])
            dem_w = dem_ds.RasterXSize * abs(dem_gt[1])
            terrain_view = max(dem_h * 1.15, dem_w / 1.25)
        except Exception:
            terrain_view = 0.0
    tokens.update({
        "VIEW_PLOT": round(max(26.0, plot_extent), 1),
        "VIEW_STREET": round(max(80.0, plot_extent * 1.8), 1),
        "VIEW_DISTRICT": round(max(320.0, plot_extent * 4.0), 1),
        "VIEW_DENSITY": round(max(145.0, plot_extent * 1.15), 1),
        "VIEW_CONTOUR": round(max(150.0, plot_extent, terrain_view), 1),
        "VIEW_WATER": round(max(320.0, plot_extent, terrain_view), 1),
        "VIEW_SUN": round(max(320.0, plot_extent, terrain_view), 1),
    })
    for key in ("PLOT", "STREET", "DISTRICT"):
        tokens["VIEW_" + key + "_M"] = str(int(round(tokens["VIEW_" + key])))
    # DEM-derived contours are dense on a small plot; label every second or
    # fifth level so the sheet stays legible. Surveyed DXF contours keep every
    # level labelled.
    if metrics.get("ground_levels_status") == "DEM-DERIVED":
        label_step = 2 if metrics.get("contour_range_m", 0) < 12 else 5
        tokens["CONTOUR_LABEL_FLAG"] = "True"
        tokens["CONTOUR_LABEL_EXPR"] = (
            f'CASE WHEN to_int("elev") % {label_step} = 0 THEN to_int("elev") END'
        )
    else:
        tokens["CONTOUR_LABEL_FLAG"] = "False"
        tokens["CONTOUR_LABEL_EXPR"] = "elev"
    metrics["view_plot_m"] = tokens["VIEW_PLOT"]
    metrics["view_street_m"] = tokens["VIEW_STREET"]
    metrics["view_district_m"] = tokens["VIEW_DISTRICT"]
    # Numbered badge symbol radius is 3.25 mm; sheet 01 panel C is the
    # tightest printed scale (126 mm map height), so it sets the inset.
    metrics["badge_radius_m"] = round(3.25 * tokens["VIEW_PLOT"] / 126.0, 2)

    with open(os.path.join(root, "05_survey", "plot_vertices.csv"), encoding="utf-8") as handle:
        vertices = list(csv.DictReader(handle))
    tokens["MAP_CX"] = round(float(survey["anchor_e"]) + sum(float(v["x_m"]) for v in vertices) / len(vertices), 2)
    tokens["MAP_CY"] = round(float(survey["anchor_n"]) + sum(float(v["y_m"]) for v in vertices) / len(vertices), 2)

    metrics, positions = engine.synthesize(cfg, metrics, root)
    tokens["METRICS"] = repr(metrics)
    tokens["POSITIONS"] = repr(positions)

    for name in ("build_constraints.py", "build_all_qgis.py", "merge_sheets.py", "board_framing.py"):
        destination = os.path.join(root, "03_working", name)
        engine.render(name + ".tpl", tokens, destination)

    engine.run_script("build_constraints.py", root)
    engine.run_script("build_all_qgis.py", root, "project + twelve sheets")
    merged = merge_pdfs(root, project["drawing_prefix"])

    if geo_metrics is not None:
        import geo_atlas

        geo_atlas.build_atlas(root, cfg, geo_metrics, project["drawing_prefix"])

    print("\nDONE:", merged, flush=True)
    print("OUTPUT ROOT:", root, flush=True)


if __name__ == "__main__":
    main()
    # The QGIS wrappers kept alive by engine.run_script are reclaimed by the
    # operating system at exit. Normal interpreter teardown would try to
    # destroy them after Qt's own shutdown and can fault on Windows.
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0)

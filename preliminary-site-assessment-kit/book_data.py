"""Build and validate book_data.json, the only input the 12-page book reads.

Every value carries an evidence mark and a source. A derived value takes the
weakest mark of its inputs. No UTM coordinate or absolute path is written.
"""

import csv
import datetime
import json
import os
import re

import yaml
from osgeo import ogr
from shapely import affinity, wkt as shapely_wkt
from shapely.geometry import Polygon

MARK_ORDER = {"measured": 0, "worked_out": 1, "assumed": 2, "not_known": 3}
BANNED_KEYS = (
    "facade_exposure", "solar_access", "sunlit_hours_mean", "svf_", "visible_",
    "mean_visibility_frequency", "twi_", "upslope_area_plot_m2", "conf_",
)
COORD_PATTERN = re.compile(r"\b(?:5[0-9]{5}\.\d+|73[0-9]{4}\.\d+|6\.6[0-9]{3}|3\.3[0-9]{3})\b")


def weakest(*marks):
    known = [m for m in marks if m in MARK_ORDER]
    return max(known, key=lambda m: MARK_ORDER[m]) if known else "not_known"


def item(value, show, mark, source):
    return {"value": value, "show": show, "mark": mark, "source": source}


def _local_geometry(root, anchor_e, anchor_n):
    with open(os.path.join(root, "05_survey", "plot_vertices.csv"), encoding="utf-8") as handle:
        vertices = list(csv.DictReader(handle))
    plot = [[float(v["x_m"]), float(v["y_m"])] for v in vertices]
    house = []
    ds = ogr.Open(os.path.join(root, "06_design", "envelope.gpkg"))
    if ds is not None:
        layer = ds.GetLayerByName("BUILDABLE")
        feature = layer.GetNextFeature() if layer is not None else None
        if feature is not None and feature.GetGeometryRef() is not None:
            geom = affinity.translate(
                shapely_wkt.loads(feature.GetGeometryRef().Clone().ExportToWkt()),
                xoff=-anchor_e, yoff=-anchor_n,
            )
            house = [[round(x, 4), round(y, 4)] for x, y in list(geom.exterior.coords)[:-1]]
    neighbours = []
    conflicts = 0
    ctx_ds = ogr.Open(os.path.join(root, "03_working", "CTX_buildings.gpkg"))
    if ctx_ds is not None:
        plot_poly = Polygon(plot)
        for layer_index in range(ctx_ds.GetLayerCount()):
            layer = ctx_ds.GetLayerByIndex(layer_index)
            for feature in layer:
                geom_ref = feature.GetGeometryRef()
                if geom_ref is None:
                    continue
                geom = affinity.translate(
                    shapely_wkt.loads(geom_ref.Clone().ExportToWkt()),
                    xoff=-anchor_e, yoff=-anchor_n,
                )
                if geom.geom_type == "MultiPolygon":
                    parts = list(geom.geoms)
                elif geom.geom_type == "Polygon":
                    parts = [geom]
                else:
                    continue
                for part in parts:
                    coords = [[round(x, 2), round(y, 2)] for x, y in list(part.exterior.coords)[:-1]]
                    neighbours.append(coords)
                    if part.intersection(plot_poly).area > 2.0:
                        conflicts += 1
    return plot, house, neighbours, conflicts


def _rule_matches(conditions, values):
    for condition in conditions.get("all", []):
        actual = values.get(condition["metric"])
        expected = condition.get("value")
        op = condition["op"]
        if actual is None and expected is not None and op != "!=":
            return False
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


def _side_point(where, plot, nudge=None):
    left = min(p[0] for p in plot)
    right = max(p[0] for p in plot)
    top = max(p[1] for p in plot)
    bottom = min(p[1] for p in plot)
    width = right - left
    height = bottom - top  # negative in the local north-east frame
    mid = left + width / 2
    if where == "east":
        x, y = right, bottom * 0.55
    elif where == "west":
        x, y = left + 0.6, bottom * 0.45
    elif where == "back":
        x, y = mid, bottom * 0.96
    elif where == "front":
        x, y = mid, bottom * 0.12
    else:
        x, y = mid, bottom * 0.5
    if nudge:
        x += float(nudge[0]) * width
        y += float(nudge[1]) * height
    return [round(x, 3), round(y, 3)]


def _book_issues(plot, values, rule_path, base_mark):
    """Fire the active tropical book rules from rules/general.yml in local metres."""
    with open(rule_path, encoding="utf-8") as handle:
        rules = yaml.safe_load(handle) or []
    active = [r for r in rules if r.get("status") == "active" and r.get("book") is True]
    active.sort(key=lambda r: (0 if r["kind"] == "constraint" else 1, -int(r.get("priority", 0)), r["id"]))
    metrics = dict(values)
    for key in ("gap_front_min_m", "gap_back_min_m", "gap_west_min_m", "gap_east_min_m"):
        metrics[key] = values[key]["value"]
    for key in ("plot_width_m", "plot_depth_m", "plot_area_m2", "footprint_coverage_pct",
                "flow_direction", "noon_highest_deg", "wind_mean_kmh", "plot_fall_m"):
        metrics[key] = values[key]["value"]
    metrics["flow_direction_at_plot"] = values["flow_direction"]["value"]
    metrics["footprint_coverage"] = (
        values["footprint_coverage_pct"]["value"] / 100.0
        if values["footprint_coverage_pct"]["value"] is not None else None
    )
    issues = []
    for rule in active:
        if not str(rule.get("reference") or "").strip():
            raise ValueError(f"Book rule '{rule.get('id')}' is missing its reference")
        if not _rule_matches(rule.get("when", {}), metrics):
            continue
        where = rule.get("where", "whole plot")
        gap = {
            "east": metrics["gap_east_min_m"],
            "west": metrics["gap_west_min_m"],
            "back": metrics["gap_back_min_m"],
            "front": metrics["gap_front_min_m"],
        }.get(where)
        needs = float(rule.get("move_needs_m") or 0)
        if needs > 0 and (gap is None or needs > gap):
            continue
        found = str(rule["found"])
        try:
            found = found.format(**metrics)
        except (KeyError, ValueError, TypeError):
            pass
        issues.append({
            "n": len(issues) + 1,
            "kind": "limit" if rule["kind"] == "constraint" else "help",
            "found": found,
            "mark": weakest(base_mark, "worked_out"),
            "where": _side_point(where, plot, rule.get("where_nudge")),
            "move": str(rule["move"]),
            "move_needs_m": needs,
            "check": str(rule["check"]),
            "reference": str(rule["reference"]),
            "rule": rule["id"],
        })
    return issues


def _sources(cfg, metrics, geo_metrics):
    survey = cfg["survey"]
    supplied = survey.get("sources") or {}
    dem = supplied.get("dem") or {}
    invented = bool(cfg["project"].get("invented_plot", False))
    measured = (
        not invented
        and str(survey.get("measurement_basis", "measured")).lower() == "measured"
        and all(str(survey.get(k) or "").strip() for k in ("measured_by", "measured_on", "measured_with"))
    )
    if invented:
        plot_product = "Invented plot for demonstration"
    elif measured:
        plot_product = "Plot sizes measured by tape. House sizes from the planned design."
    else:
        plot_product = "Plot sizes estimated from a map. House sizes from the drawn plan."
    sources = [
        {
            "id": "plot_shape",
            "plain_name": "Plot shape and sizes",
            "product": plot_product,
            "date": str(survey.get("measured_on") or "not recorded"),
            "licence": ("Invented for demonstration" if invented else
                        "Supplied by the site owner" if measured else
                        "Estimated from a public map"),
            "credit": str(survey.get("measured_by") or "not recorded"),
        },
        {
            "id": "buildings",
            "plain_name": "Buildings nearby",
            "product": ("Not used: neighbours are invented for this example" if invented else
                        "Google Open Buildings v3, confidence >= 0.75"),
            "date": "Not used" if invented else "May 2023",
            "licence": "Not used" if invented else "CC BY 4.0",
            "credit": "Not used" if invented else "Google Open Buildings",
        },
        {
            "id": "ground_height",
            "plain_name": "Ground height",
            "product": str(dem.get("product") or ""),
            "date": str(dem.get("date") or ""),
            "licence": str(dem.get("licence") or ""),
            "credit": str(dem.get("credit") or ""),
        },
        {
            "id": "sun",
            "plain_name": "Sun",
            "product": "Clear-sky solar position from latitude and date",
            "date": "2025",
            "licence": "Public domain",
            "credit": "Calculated by the assessment engine",
        },
        {
            "id": "wind",
            "plain_name": "Wind",
            "product": "Open-Meteo historical weather archive, 10 m wind",
            "date": f"{metrics.get('wind_period', '2015-2025')}",
            "licence": "CC BY 4.0",
            "credit": "Weather data by Open-Meteo.com",
        },
        {
            "id": "window_advice",
            "plain_name": "Window and shade advice",
            "product": "Building Energy Efficiency Guideline for Nigeria",
            "date": "2016",
            "licence": "Public guideline",
            "credit": "Building Energy Efficiency Guideline for Nigeria",
        },
    ]
    for source in sources:
        for field in ("product", "date", "licence", "credit"):
            if not str(source.get(field) or "").strip():
                raise ValueError(
                    f"Book source '{source['id']}' is missing {field}. "
                    "Fill the source line in the config before the book can be issued."
                )
    return sources


def build_book_data(cfg, metrics, geo_metrics, root):
    survey, project = cfg["survey"], cfg["project"]
    invented = bool(project.get("invented_plot", False))
    measured = (
        not invented
        and str(survey.get("measurement_basis", "measured")).lower() == "measured"
        and all(str(survey.get(k) or "").strip() for k in ("measured_by", "measured_on", "measured_with"))
    )
    base_mark = "measured" if measured else "assumed"
    derived = weakest(base_mark, "worked_out")
    terrain = (geo_metrics or {}).get("terrain") or {}
    solar = (geo_metrics or {}).get("solar") or {}
    morph = (geo_metrics or {}).get("morphology") or {}
    wind = (geo_metrics or {}).get("wind") or {}
    field = cfg.get("field_evidence") or {}

    plot, house, neighbours, conflicts = _local_geometry(
        root, float(survey["anchor_e"]), float(survey["anchor_n"])
    )
    filter_path = os.path.join(root, "03_working", "context_filter.json")
    if os.path.exists(filter_path):
        with open(filter_path, encoding="utf-8") as handle:
            conflicts += int(json.load(handle).get("excluded") or 0)
    values = {}

    def put(key, number, fmt, mark, source):
        values[key] = item(number, fmt.format(number) if number is not None else "", mark, source)

    put("plot_width_m", metrics.get("plot_width_m"), "{:.2f} m", derived, "plot_shape")
    put("plot_depth_m", metrics.get("plot_depth_m"), "{:.2f} m", derived, "plot_shape")
    put("plot_area_m2", metrics.get("plot_area_m2"), "about {:.0f} m2", derived, "plot_shape")
    put("footprint_w", metrics.get("footprint_w"), "{:.2f} m", derived, "plot_shape")
    put("footprint_d", metrics.get("footprint_d"), "{:.2f} m", derived, "plot_shape")
    put("footprint_area_m2", metrics.get("footprint_area_m2"), "{:.2f} m2", derived, "plot_shape")
    coverage = metrics.get("footprint_coverage")
    put("footprint_coverage_pct", round(coverage * 100, 1) if coverage is not None else None,
        "{:.1f}%", derived, "plot_shape")
    for side in ("front", "back", "west", "east"):
        for bound in ("min", "max"):
            key = f"gap_{side}_{bound}_m"
            number = metrics.get(key)
            hide = base_mark == "assumed" and not invented
            show = "" if hide or number is None else f"{number:.2f} m"
            values[key] = item(None if hide else number, show,
                               weakest(base_mark, "worked_out"), "plot_shape")

    fall = terrain.get("plot_fall_m")
    values["plot_fall_m"] = item(
        fall, "" if fall is None else f"about {fall:.1f} m", weakest(derived, "worked_out"), "ground_height"
    )
    direction = terrain.get("flow_direction_at_plot")
    direction_word = {
        "N": "front", "S": "back", "W": "west", "E": "east",
        "NE": "front and east", "NW": "front and west",
        "SE": "back and east", "SW": "back and west",
    }.get(direction, direction)
    values["flow_direction"] = item(
        direction_word, "" if not direction_word else str(direction_word),
        weakest(derived, "worked_out"), "ground_height"
    )
    for key, label in (("flood_level_m", "Highest flood mark"),
                       ("borehole_water_level_m", "Depth of water below ground")):
        number = field.get(key)
        values[key] = item(number, "" if number is None else f"{number:.2f} m",
                           "measured" if number is not None else "not_known", "field_evidence")
    values["neighbour_storeys"] = item(
        field.get("neighbour_storeys"),
        "" if field.get("neighbour_storeys") is None else str(field["neighbour_storeys"]),
        "measured" if field.get("neighbour_storeys") is not None else "not_known",
        "field_evidence",
    )
    noon_hi = solar.get("noon_highest_deg")
    noon_lo = solar.get("noon_lowest_deg")
    values["noon_highest_deg"] = item(noon_hi, "" if noon_hi is None else f"{noon_hi:.0f} degrees",
                                      "worked_out", "sun")
    values["noon_lowest_deg"] = item(noon_lo, "" if noon_lo is None else f"{noon_lo:.0f} degrees",
                                     "worked_out", "sun")
    values["wind_prevailing"] = item(
        metrics.get("wind_prevailing_label"),
        "" if not metrics.get("wind_prevailing_label") else str(metrics["wind_prevailing_label"]),
        "worked_out", "wind",
    )
    wind_mean = metrics.get("wind_mean")
    values["wind_mean_kmh"] = item(
        wind_mean, "" if wind_mean is None else f"{wind_mean:.1f} km/h", "worked_out", "wind"
    )
    cover_pct = morph.get("ground_coverage_pct")
    values["context_coverage_pct"] = item(
        round(cover_pct) if cover_pct is not None else None,
        "" if cover_pct is None else f"{round(cover_pct)}%",
        "worked_out", "buildings",
    )

    west_min = values["gap_west_min_m"]["value"]
    back_min = values["gap_back_min_m"]["value"]
    front_min = values["gap_front_min_m"]["value"]
    east_min = values["gap_east_min_m"]["value"]
    rule_path = os.path.join(os.path.dirname(__file__), "rules", "general.yml")
    issues = _book_issues(plot, values, rule_path, derived)

    checks = [
        {"who": "You", "what": "True north", "how": "Stand at the gate, facing the road. Read a phone compass. Take a photo.", "answer": ""},
        {"who": "You", "what": "Flood mark", "how": "Ask three neighbours. Measure the highest mark from the road.", "answer": ""},
        {"who": "You", "what": "Gaps", "how": "Tape each gap at both ends and the middle.", "answer": ""},
        {"who": "You", "what": "Neighbours", "how": "Count floors. Photograph each side.", "answer": ""},
        {"who": "You", "what": "Drain", "how": "Find it. Is it blocked? Which way does it run?", "answer": ""},
        {"who": "Surveyor", "what": "Corners and levels", "how": "Registered survey plan with spot levels.", "answer": ""},
        {"who": "Engineer", "what": "Soil and water depth", "how": "Soil test, with the water level written down in the wet season.", "answer": ""},
        {"who": "Planning office", "what": "Rules", "how": "Gaps, height and coverage allowed on this plot, in writing.", "answer": ""},
    ]

    narrow = west_min is not None and west_min < 2.0
    tight_back = back_min is not None and back_min < 1.5
    small = (values["plot_area_m2"]["value"] or 0) < 300
    has_plan = values["footprint_coverage_pct"]["value"] is not None
    tight = narrow and tight_back and small and has_plan
    lead = project.get("book_lead") or (
        "A small, narrow plot. The planned house fits, but it uses almost all the width. "
        "There is no spare land to fix heat, rain or privacy later, so the design has to "
        "deal with them now." if tight else
        "A first look at the plot. The sizes and what is not yet known are set out on the "
        "pages that follow, so you can decide what to check before design starts."
    )
    status = project.get("book_status") or (
        "Ready to start sketching. Not ready to build." if tight
        else "Read the checks before you commit to a plan."
    )

    data = {
        "book": {
            "title": "Preliminary Site Assessment",
            "public": bool(project.get("book_public", False)),
            "invented_plot": bool(project.get("invented_plot", False)),
            "invented_neighbours": bool(project.get("invented_neighbours", False)),
            "version": project.get("book_version", "0.6.0"),
            "issued": project.get("date_display") or datetime.date.today().isoformat(),
            "prepared_by": str(project.get("prepared_by") or "not recorded"),
        },
        "survey": {
            "measured_by": survey.get("measured_by"),
            "measured_on": survey.get("measured_on"),
            "measured_with": survey.get("measured_with"),
            "measurement_basis": survey.get("measurement_basis", "measured"),
            "house_status": survey.get("house_status", "proposed"),
        },
        "values": values,
        "geometry": {
            "unit": "m",
            "origin": "north-west corner",
            "plot": plot,
            "house": house,
            "neighbours": neighbours,
            "road_sides": list(survey.get("road_sides") or ["front"]),
        },
        "issues": issues,
        "checks": checks,
        "sources": _sources(cfg, metrics, geo_metrics),
        "copy": {"page_1_lead": lead, "page_1_status": status},
        "context_conflicts": conflicts,
        "context_conflict_note": (
            f"{conflicts} mapped building outline(s) overlap the plot and need checking on site."
            if conflicts else ""
        ),
    }
    validate(data)
    return data


def validate(data):
    """Refuse to issue a book with missing credits, bad marks or hidden coordinates."""
    schema = json.load(open(os.path.join(os.path.dirname(__file__), "book", "schema.json"), encoding="utf-8"))
    for key in schema["required"]:
        if key not in data:
            raise ValueError(f"book_data.json is missing '{key}'")
    for key, value in data["values"].items():
        if any(bad in key.lower() for bad in BANNED_KEYS):
            raise ValueError(f"book_data.json contains a banned metric: {key}")
        if value.get("mark") not in MARK_ORDER:
            raise ValueError(f"Invalid mark on {key}: {value.get('mark')}")
        if value["mark"] == "not_known" and value["value"] is not None:
            raise ValueError(f"not_known value {key} must have a null value")
        if COORD_PATTERN.search(str(value.get("show", ""))):
            raise ValueError(f"Coordinate-like text in value {key}")
    for source in data["sources"]:
        for field in ("product", "date", "licence", "credit"):
            if not str(source.get(field) or "").strip():
                raise ValueError(f"Book source '{source['id']}' is missing {field}")
    text = json.dumps(data)
    for forbidden in ("UTM_E_m", "UTM_N_m", "anchor_e", "anchor_n"):
        if forbidden in text:
            raise ValueError(f"book_data.json contains a coordinate field: {forbidden}")
    return True

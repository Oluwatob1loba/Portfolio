"""Board-facing framing, generated from site.yml and the design-move rulebook.

No prose in this file is authored per project. Every claim is either measured,
derived from a reproducible step, or explicitly scheduled for survey.
"""

M = {{METRICS}}
PREFIX = "{{PREFIX}}"

GROUND_STATUS = M.get("ground_levels_status", "NOT SUPPLIED")
CONTOUR_MOVE = (
    "Do not adopt an assumed level plane. Commission a level survey before setting finished-floor levels."
    if GROUND_STATUS == "NOT SUPPLIED"
    else "Adopt a single-level ground plane; reserve cut and fill for local threshold adjustment only."
)
CONTOUR_EVIDENCE = M.get("contour_evidence", ["GROUND LEVELS NOT SUPPLIED."])
CONTOUR_PANEL = M.get("contour_panel", ["GROUND LEVELS NOT SUPPLIED"])
CONTOUR_SOURCE = M.get("contour_source_name", "ground levels not supplied")
CONTOUR_NOTE = (
    f"{M['contour_interval_m']:.0f} m interval"
    if GROUND_STATUS != "NOT SUPPLIED"
    else "no contour interval applies"
)
TERRAIN_EVIDENCE = M.get("terrain_evidence", ["TERRAIN RASTERS NOT SUPPLIED."])
TERRAIN_PANEL = M.get("terrain_panel", ["TERRAIN RASTERS NOT SUPPLIED"])
TERRAIN_SOURCE = M.get("terrain_source_name", "terrain rasters not supplied")
TERRAIN_METHOD = (
    "gdaldem hillshade; indicative"
    if M.get("dem_available", False)
    else "no terrain raster produced"
)
WATER_METHOD = (
    "D8 flow accumulation; indicative"
    if M.get("dem_available", False)
    else "no flow raster produced"
)

BOARD_KICKER = "{{BOARD_KICKER}}"
BOARD_CAVEAT = (
    "ISSUED FOR PRELIMINARY REVIEW ONLY  /  DIMENSIONS FROM MEASURED SURVEY, "
    "SUBJECT TO VERIFICATION  /  NOT FOR CONSTRUCTION"
)


def src(*lines):
    return list(lines) + [
        "WORKING CRS   EPSG:32631 / WGS 84 UTM 31N",
        "SURVEY BASIS  measured boundary + footprint",
    ]


def sheet(n, title, section, move, evidence, panel_title, panel, sources):
    return {
        "n": n,
        "title": title,
        "eyebrow": f"{n:02d}  /  PRELIMINARY SITE ANALYSIS",
        "section": section,
        "move": move,
        "evidence": evidence,
        "panel_title": panel_title,
        "panel": panel,
        "sources": sources,
    }


BOARD = {
    1: sheet(
        1, "Site Location and Context", "SITE LOCATION AND CONTEXT",
        "No design response at this stage. The measured boundary is the basis of all subsequent assessment.",
        [
            f"NW corner {M.get('anchor_display', M['anchor_e'] + ' E, ' + M['anchor_n'] + ' N')}.",
            f"{M['vertex_count']} measured boundary vertices.",
            f"Plot {M['frontage_m']:.2f} m x {M['depth_m']:.2f} m.",
            f"Context: {M['cell_name']} footprints.",
        ],
        "SCALE OF ASSESSMENT",
        [
            f"A  DISTRICT CONTEXT      {M['context_buffer_m']:.0f} m",
            f"B  STREET AND PLOTS       {M['street_extent_m']:.0f} m",
            f"C  THE PLOT               {M['plot_extent_m']:.0f} m",
            "",
            f"PLOT FRONTAGE     {M['frontage_m']:>7.2f} m",
            f"PLOT DEPTH        {M['depth_m']:>7.2f} m",
            f"BOUNDARY VERTICES {M['vertex_count']:>7d}",
            "",
            "Imagery is context only and",
            "is not survey control.",
        ],
        src(f"{M['boundary_layer']} / {M['footprint_layer']}", M["cell_name"]),
    ),
    2: sheet(
        2, "Site Density and Figure-Ground", "SITE DENSITY AND FIGURE-GROUND",
        "Treat neighbouring footprints as outline evidence only; confirm massing on site before design development.",
        [
            f"{M['context_count']} footprints within a {M['context_buffer_m']:.0f} m buffer.",
            f"Open Buildings confidence >= {M['min_confidence']:.2f}.",
            f"Confidence range {M['conf_min']:.4f} - {M['conf_max']:.4f}.",
            "Figure-ground drawn at 1:500 on A2.",
        ],
        "SCHEDULE OF CONTEXT",
        [
            f"FOOTPRINTS MAPPED    {M['context_count']:>8d}",
            f"CONFIDENCE MIN       {M['conf_min']:>8.4f}",
            f"CONFIDENCE MAX       {M['conf_max']:>8.4f}",
            f"CONFIDENCE MEAN      {M['conf_mean']:>8.4f}",
            f"CLIP BUFFER          {M['context_buffer_m']:>6.0f} m",
            "",
            "HEIGHTS / STOREYS",
            "  To be confirmed by survey.",
            "",
            "Footprints denote outline",
            "only; no use is implied.",
        ],
        src(M["cell_name"], f"QGIS / GDAL; {M['context_buffer_m']:.0f} m plot buffer"),
    ),
    3: sheet(
        3, "Neighbouring Development", "NEIGHBOURING DEVELOPMENT",
        "Defer overlooking and screening decisions until storey heights and window positions are surveyed.",
        [
            "Open Buildings supplies outlines",
            "and confidence, not storey heights.",
            "No floor counts or view cones",
            "are available at this stage.",
        ],
        "SURVEY LIMITATIONS",
        [
            "AVAILABLE",
            f"  outline geometry  {M['context_count']:>6d}",
            f"  confidence min    {M['conf_min']:>6.4f}",
            "",
            "REQUIRED BEFORE DETAILED DESIGN",
            "  storey heights / floor counts",
            "  window and balcony positions",
            " overlooking and view cones",
            "  adjoining plots",
            "",
            "Screening is held in abeyance.",
        ],
        src(M["cell_name"], "QGIS / GDAL; outline evidence only"),
    ),
    4: sheet(
        4, "Ground Levels and Contours", "GROUND LEVELS AND CONTOURS",
        CONTOUR_MOVE,
        CONTOUR_EVIDENCE,
        "ELEVATION SCHEDULE (m)" if GROUND_STATUS != "NOT SUPPLIED" else "GROUND LEVEL STATUS",
        CONTOUR_PANEL,
        src(CONTOUR_SOURCE, CONTOUR_NOTE),
    ),
    5: sheet(
        5, "Indicative Solar Exposure", "INDICATIVE SOLAR EXPOSURE",
        M["solar_move"],
        TERRAIN_EVIDENCE,
        "ASSESSMENT BASIS",
        TERRAIN_PANEL,
        src(TERRAIN_SOURCE, TERRAIN_METHOD),
    ),
    6: sheet(
        6, "Indicative Drainage Pathways", "INDICATIVE DRAINAGE PATHWAYS",
        M["water_move"],
        TERRAIN_EVIDENCE,
        "ASSESSMENT BASIS",
        TERRAIN_PANEL,
        src(TERRAIN_SOURCE, WATER_METHOD),
    ),
    7: sheet(
        7, "Wind Climate", "WIND CLIMATE",
        M["wind_move"],
        [
            f"{M['wind_hours']:,} hourly records, {M['wind_period']}.",
            f"Prevailing {M['wind_prevailing_label']} at {M['wind_prevailing_deg']:.0f} deg.",
            f"Mean speed {M['wind_mean']:.2f} km/h.",
            f"Calm (<1 km/h) {M['wind_calm']:.2f}%.",
        ],
        "WIND REGISTER",
        [
            f"HOURS           {M['wind_hours']:>8,d}",
            f"MEAN SPEED      {M['wind_mean']:>7.2f} km/h",
            f"PREVAILING      {M['wind_prevailing_deg']:>7.0f} deg",
            f"CALM <1 KM/H    {M['wind_calm']:>7.2f} %",
            "",
            f"SOURCE GRID  {M['wind_lat']} N",
            f"             {M['wind_lon']} E",
            "",
            "District-scale climate grid;",
            "not an on-site anemometer.",
        ],
        src("Open-Meteo archive API", "16 sectors; hourly 10 m wind"),
    ),
    8: sheet(
        8, "Measured Building Envelope", "MEASURED BUILDING ENVELOPE",
        "Use the measured footprint as the design envelope; no statutory setback is inferred at this stage.",
        [
            f"Footprint {M['footprint_w']:.2f} m x {M['footprint_d']:.2f} m.",
            "Derived from the measured DXF",
            "layer, not from a standard.",
            f"Front clearance {M['front_clearance_m']:.2f} m.",
        ],
        "MEASURED CLEARANCES",
        [
            f"FRONT        {M['front_clearance_m']:>7.2f} m",
            f"WEST         {M['west_clearance_m']:>7.2f} m",
            f"EAST         {M['east_clearance_m']:>7.2f} m",
            f"REAR         {M['rear_clearance_m']:>7.2f} m",
            "",
            f"FOOTPRINT    {M['footprint_w']:>5.2f} x {M['footprint_d']:.2f} m",
            "",
            "Setbacks require confirmation",
            "from the planning authority.",
        ],
        src(M["footprint_layer"], "no numeric standard applied"),
    ),
    9: sheet(
        9, "Site Constraints", "SITE CONSTRAINTS",
        "Each constraint is paired with a mitigation in the Design Response Schedule, Sheet 12.",
        M["constraint_evidence"],
        "CONSTRAINTS REGISTER",
        M["constraint_panel"],
        src("06_design/constraints.gpkg (points 1-5)", "01_field/matrix.csv (10-row schedule)"),
    ),
    10: sheet(
        10, "Design Opportunities", "DESIGN OPPORTUNITIES",
        "Each opportunity is paired with a design response in the Design Response Schedule, Sheet 12.",
        M["opportunity_evidence"],
        "OPPORTUNITIES REGISTER",
        M["opportunity_panel"],
        src("06_design/constraints.gpkg (points 6-10)", "01_field/matrix.csv (10-row schedule)"),
    ),
    11: sheet(
        11, "Basis of Assessment and Limitations", "BASIS OF ASSESSMENT AND LIMITATIONS",
        "This preliminary submission is limited to measured geometry and derived analysis; unconfirmed items are scheduled for survey.",
        [
            "Dimensions are taken from the",
            "measured DXF boundary and footprint.",
            "Derived layers are reproducible",
            "from the engine scripts.",
            "No field survey is assumed.",
        ],
        "ITEMS REQUIRING SURVEY",
        M["gap_panel"],
        src("01_field/methodology.md", "01_field/data_inventory.md"),
    ),
    12: sheet(
        12, "Design Response Schedule", "DESIGN RESPONSE SCHEDULE",
        "Each design response is traceable to a numbered finding in the constraints and opportunities register.",
        [
            "Ten responses: five constraints",
            "and five opportunities.",
            "The full schedule is held in",
            "01_field/matrix.csv. Locations",
            "are recorded in constraints.gpkg.",
        ],
        "SCHEDULE NOTES",
        [
            "LEFT   numbered finding and",
            "       evidence status",
            "RIGHT  the design response",
            "       that it supports",
            "",
            "CONSTRAINT   -> mitigation",
            "OPPORTUNITY  -> design use",
            "",
            M["rule_source_note"],
            f"LIBRARY  {M['heuristic_library_count']} entries / v{M['heuristic_library_version']}",
            f"ACTIVE   {M['heuristic_active_count']} evaluated rules",
            "",
            f"Issue {M['issue']} - preliminary only.",
        ],
        src("01_field/matrix.csv (10 rows)", "06_design/constraints.gpkg (10 points)"),
    ),
}

REGISTER_ROWS = [
    (1, "Measured plot boundary",
     f"{M['boundary_layer']}; {M['vertex_count']} vertices; {M['frontage_m']:.2f} m x {M['depth_m']:.2f} m",
     "MEASURED  /  basis of assessment"),
    (2, "Measured building footprint",
     f"{M['footprint_layer']}; {M['footprint_w']:.2f} m x {M['footprint_d']:.2f} m at the measured anchor",
     "MEASURED  /  no statutory setback applied"),
    (3, M.get("contour_register", ("Ground levels", "GROUND LEVELS NOT SUPPLIED", "GAP  /  level survey required"))[0],
     M.get("contour_register", ("Ground levels", "GROUND LEVELS NOT SUPPLIED", "GAP  /  level survey required"))[1],
     M.get("contour_register", ("Ground levels", "GROUND LEVELS NOT SUPPLIED", "GAP  /  level survey required"))[2]),
    (4, "Neighbouring footprints",
     f"{M['context_count']} Open Buildings footprints within {M['context_buffer_m']:.0f} m",
     "DERIVED  /  storey heights not available"),
    (5, "Wind climate record",
     f"{M['wind_hours']:,} hourly records, {M['wind_period']}; prevailing {M['wind_prevailing_label']}",
     "DERIVED  /  district-scale climate grid"),
    (6, M.get("terrain_register", ("Terrain rasters", "DEM NOT SUPPLIED", "GAP  /  finer DEM required"))[0],
     M.get("terrain_register", ("Terrain rasters", "DEM NOT SUPPLIED", "GAP  /  finer DEM required"))[1],
     M.get("terrain_register", ("Terrain rasters", "DEM NOT SUPPLIED", "GAP  /  finer DEM required"))[2]),
]

"""One-time tool: turn the verified working scripts into config-driven templates.

Run from inside 10_engine with the OSGeo4W Python. The templates contain
{{TOKEN}} placeholders; run.py substitutes values from site.yml.
This file is kept in the repository so the derivation is auditable.
"""

import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), "03_working")
DST = os.path.join(HERE, "templates")
if not os.path.isdir(SRC):
    raise SystemExit(
        "make_templates.py is a provenance tool: it needs the original "
        "source working scripts beside this folder. It is not needed "
        "to run the engine; the generated templates are already in templates/."
    )
os.makedirs(DST, exist_ok=True)

COMMON = [
    (r'r"C:\OSGeo4W\apps\qgis"', r'r"{{QGIS_PREFIX}}"'),
]

APP_REUSE = (
    ('QgsApplication.setPrefixPath(r"{{QGIS_PREFIX}}", True)\napp = QgsApplication([], False)\napp.initQgis()',
     'app = QgsApplication.instance()\nif app is None:\n'
     '    QgsApplication.setPrefixPath(r"{{QGIS_PREFIX}}", True)\n'
     '    app = QgsApplication([], False)\n'
     '    app.initQgis()'),
)

SPECS = {
    "build_taped_plot.py": [
        ('        if "A-SITE-BNDY" not in layer_name:\n            continue',
         '        if "{{MANUAL_GEOMETRY}}" != "1" and "{{BOUNDARY_LAYER}}" not in layer_name:\n            continue'),
        ('Source: 02_raw/contours/example_boundary.dxf, layer A-SITE-BNDY.',
         'Source: {{BOUNDARY_SOURCE_LABEL}}, layer {{BOUNDARY_LAYER}}.'),
        ('DXF = os.path.join(ROOT, "02_raw", "contours", "example_boundary.dxf")',
         'DXF = r"{{BOUNDARY_DXF}}"'),
        ('ANCHOR_X, ANCHOR_Y = 500000.00, 700000.00  # user-supplied NW plot fence corner',
         'ANCHOR_X, ANCHOR_Y = {{ANCHOR_E}}, {{ANCHOR_N}}  # measured NW plot fence corner'),
        ('start = (1000.0000000000, 2000.0000000000)',
         'start = ({{LOCAL_ORIGIN_X}}, {{LOCAL_ORIGIN_Y}})'),
        ('/ 100.0', '/ {{UNITS_PER_M}}'),
    ],
    "build_envelope.py": [
        ('        if "A-SITE-BLDG" not in name:\n            continue',
         '        if "{{MANUAL_GEOMETRY}}" != "1" and "{{FOOTPRINT_LAYER}}" not in name:\n            continue'),
        ('DXF = os.path.join(ROOT, "02_raw", "contours", "example_boundary.dxf")',
         'DXF = r"{{FOOTPRINT_DXF}}"'),
        ('ANCHOR_X, ANCHOR_Y = 500000.00, 700000.00',
         'ANCHOR_X, ANCHOR_Y = {{ANCHOR_E}}, {{ANCHOR_N}}'),
        ('PLOT_X0, PLOT_Y0 = 1000.0000000000, 2000.0000000000',
         'PLOT_X0, PLOT_Y0 = {{LOCAL_ORIGIN_X}}, {{LOCAL_ORIGIN_Y}}'),
        ('"A-SITE-BLDG"', '"{{FOOTPRINT_LAYER}}"'),
        ('"measured footprint 7.86 x 11.36 m"', '"{{FOOTPRINT_RULE}}"'),
        ('/ 100.0', '/ {{UNITS_PER_M}}'),
    ],
    # build_contours.py is engine-authored, not derived from the original
    # working script: it supports DXF, DEM and ground-levels-not-supplied modes.
    "filter_open_buildings.py": [
        ('SOURCE = os.path.join(ROOT, "02_raw", "buildings", "103_buildings.csv.gz")',
         'SOURCE = r"{{CONTEXT_CELL}}"'),
        ('BUFFER_M = 250.0', 'BUFFER_M = {{CONTEXT_BUFFER_M}}'),
        ('MIN_CONFIDENCE = 0.75', 'MIN_CONFIDENCE = {{MIN_CONFIDENCE}}'),
        ('LAT_CENTRE, LON_CENTRE = 6.500000, 3.400000  # from measured plot NW anchor, not the brief\'s approximate centre',
         'LAT_CENTRE, LON_CENTRE = {{LAT_CENTRE}}, {{LON_CENTRE}}  # derived from the measured anchor'),
        ('DEG_MARGIN = 0.0032  # ~350 m at this latitude, generous prefilter',
         'DEG_MARGIN = {{DEG_MARGIN}}  # derived from the context buffer'),
    ],
    "build_wind_analysis.py": [
        ('SOURCE = os.path.join(ROOT, "02_raw", "climate", "wind_hourly_2015_2025.csv")',
         'SOURCE = r"{{WIND_JSON}}"'),
        ('"Example Site  |  2015-2025 hourly wind at 10 m\\n"',
         '"{{SITE_NAME}}  |  {{WIND_PERIOD}} hourly wind at 10 m\\n"'),
        ('"Grid point 6.5000 N, 3.4000 E  |  calm (<1 km/h) excluded: "',
         '"{{WIND_GRID_DISPLAY}}  |  calm (<1 km/h) excluded: "'),
        ('    print("WROTE:", CSV_OUT, SVG_OUT, sep="\\n  ")',
         '    summary = {\n'
         '        "hours": len(times),\n'
         '        "valid": int(valid.sum()),\n'
         '        "calm_pct": round(float(calm.mean() * 100), 2),\n'
         '        "mean_kmh": round(float(speeds[~calm].mean()), 2),\n'
         '        "prevailing_deg": round(prevailing * sector_width, 1),\n'
         '    }\n'
         '    summary_path = os.path.join(os.path.dirname(SVG_OUT), "wind_summary.json")\n'
         '    with open(summary_path, "w", encoding="utf-8") as handle:\n'
         '        json.dump(summary, handle, indent=2)\n'
         '    print("WROTE:", CSV_OUT, SVG_OUT, summary_path, sep="\\n  ")'),
    ],
    "build_envelope_check.py": [
        ('app.exitQgis()\n', ''),
    ] + list(APP_REUSE),
    "build_sheets.py": [
        ('PCX, PCY = 500004.70, 699990.80', 'PCX, PCY = {{MAP_CX}}, {{MAP_CY}}'),
        ('"PSA-{sheet[\'n\']:02d}   {sheet[\'section\']}"',
         '"{{PREFIX}}-{sheet[\'n\']:02d}   {sheet[\'section\']}"'),
        ('"PROJECT  EXAMPLE RESIDENTIAL SITE"', '"PROJECT  {{SITE_NAME}}"'),
        ('"SITE     LOCATION WITHHELD",', '"{{SITE_LINE}}",'),
        ('"COORDINATE WITHHELD",', '"{{ANCHOR_DISPLAY}}",'),
        ('"sources": src("        example_contours_3d.dxf (UTM31N)"),',
         '"sources": src("        {{CONTOUR_LABEL}}"),'),
    ] + list(APP_REUSE) + [('app.exitQgis()\n', '')],
    "merge_sheets.py": [
        ('"PSA_sheets_01-12.pdf"', '"{{PREFIX}}_sheets_01-12.pdf"'),
        ('"PSA-" in text', '"{{PREFIX}}-" in text'),
    ],
}

for name, replacements in SPECS.items():
    with open(os.path.join(SRC, name), encoding="utf-8") as handle:
        text = handle.read()
    for old, new in COMMON + replacements:
        if old not in text:
            if (old, new) in COMMON:
                continue
            raise SystemExit(f"MISSING in {name}: {old[:80]!r}")
        text = text.replace(old, new)
    if name == "build_constraints.py":
        pass
    with open(os.path.join(DST, name + ".tpl"), "w", encoding="utf-8") as handle:
        handle.write(text)
    print("TEMPLATE", name, len(text))

# build_constraints.py needs its hard-coded POSITIONS dict replaced by a token.
with open(os.path.join(SRC, "build_constraints.py"), encoding="utf-8") as handle:
    text = handle.read()
for old, new in COMMON:
    text = text.replace(old, new)
text = text.replace('ANCHOR_X, ANCHOR_Y = 500000.00, 700000.00',
                    'ANCHOR_X, ANCHOR_Y = {{ANCHOR_E}}, {{ANCHOR_N}}')
text, count = re.subn(
    r'POSITIONS = \{.*?\n\}',
    'POSITIONS = {{POSITIONS}}',
    text,
    flags=re.S,
)
assert count == 1, "Could not replace POSITIONS"
with open(os.path.join(DST, "build_constraints.py.tpl"), "w", encoding="utf-8") as handle:
    handle.write(text)
print("TEMPLATE build_constraints.py", len(text))

# One process, one QgsApplication: create the project and then the layouts.
with open(os.path.join(DST, "build_envelope_check.py.tpl"), encoding="utf-8") as handle:
    project_body = handle.read()
with open(os.path.join(DST, "build_sheets.py.tpl"), encoding="utf-8") as handle:
    sheets_body = handle.read()
app_block = (
    'app = QgsApplication.instance()\n'
    'if app is None:\n'
    '    QgsApplication.setPrefixPath(r"{{QGIS_PREFIX}}", True)\n'
    '    app = QgsApplication([], False)\n'
    '    app.initQgis()\n'
)
assert app_block in sheets_body
sheets_body = sheets_body.replace(app_block, "", 1)
combined = project_body + "\n\n# ---------------- Layouts and export ----------------\n" + sheets_body
# Use a local project object so running the kit inside QGIS does not clear the
# user's active project. The batch launcher sees identical output files.
combined = combined.replace("project = QgsProject.instance()", "project = QgsProject()")
with open(os.path.join(DST, "build_all_qgis.py.tpl"), "w", encoding="utf-8") as handle:
    handle.write(combined)
print("TEMPLATE build_all_qgis.py", len(combined))

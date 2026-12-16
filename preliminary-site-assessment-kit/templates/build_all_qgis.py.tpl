"""Rebuild placement_check.qgz with the boundary and measured building footprint."""

import os
from qgis.PyQt.QtGui import QColor, QPainter
from qgis.core import (
    QgsApplication,
    QgsCoordinateReferenceSystem,
    QgsFillSymbol,
    QgsLineSymbol,
    QgsProject,
    QgsColorRampShader,
    QgsGradientColorRamp,
    QgsPalLayerSettings,
    QgsRasterLayer,
    QgsRasterShader,
    QgsSingleBandPseudoColorRenderer,
    QgsRuleBasedRenderer,
    QgsSingleSymbolRenderer,
    QgsTextFormat,
    QgsVectorLayer,
    QgsVectorLayerSimpleLabeling,
)

app = QgsApplication.instance()
if app is None:
    QgsApplication.setPrefixPath(r"{{QGIS_PREFIX}}", True)
    app = QgsApplication([], False)
    app.initQgis()

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
boundary = os.path.join(root, "03_working", "plot_utm31_provisional.gpkg")
envelope = os.path.join(root, "06_design", "envelope.gpkg")
out = os.path.join(root, "05_survey", "placement_check.qgz")

project = QgsProject()
project.clear()
project.setCrs(QgsCoordinateReferenceSystem("EPSG:32631"))

context_path = os.path.join(root, "03_working", "CTX_buildings.gpkg")
context_layer = QgsVectorLayer(context_path, "CTX_buildings", "ogr")
if context_layer.isValid():
    context_layer.setRenderer(
        QgsSingleSymbolRenderer(
            QgsFillSymbol.createSimple(
                {
                    "color": "221,216,206,255",
                    "outline_color": "189,183,171,255",
                    "outline_width": "0.2",
                    "outline_width_unit": "MM",
                    "style": "solid",
                }
            )
        )
    )
    project.addMapLayer(context_layer)

plot_layer = QgsVectorLayer(boundary, "PLOT_boundary UTM31", "ogr")
assert plot_layer.isValid()
plot_layer.setRenderer(
    QgsSingleSymbolRenderer(
        QgsFillSymbol.createSimple(
            {
                "color": "178,58,43,56",
                "outline_color": "178,58,43,255",
                "outline_width": "0.5",
                "outline_width_unit": "MM",
                "style": "solid",
            }
        )
    )
)
project.addMapLayer(plot_layer)

build_layer = QgsVectorLayer(envelope + "|layername=BUILDABLE", "BUILDABLE measured", "ogr")
assert build_layer.isValid()
build_layer.setRenderer(
    QgsSingleSymbolRenderer(
        QgsFillSymbol.createSimple(
            {
                "color": "21,24,28,150",
                "outline_color": "21,24,28,255",
                "outline_width": "0.4",
                "outline_width_unit": "MM",
                "outline_style": "solid",
                "style": "solid",
            }
        )
    )
)
project.addMapLayer(build_layer)

contours_path = os.path.join(root, "04_analysis", "contours_utm31.gpkg")
contours_layer = QgsVectorLayer(contours_path, "contours_utm31", "ogr")
if contours_layer.isValid():
    root_rule = QgsRuleBasedRenderer.Rule(None)
    minor = QgsLineSymbol.createSimple(
        {"line_color": "170,165,156,255", "line_width": "0.15", "line_width_unit": "MM"}
    )
    major = QgsLineSymbol.createSimple(
        {"line_color": "91,87,79,255", "line_width": "0.4", "line_width_unit": "MM"}
    )
    root_rule.appendChild(QgsRuleBasedRenderer.Rule(major, label="every 5th contour", filterExp="elev % 5 = 0"))
    root_rule.appendChild(QgsRuleBasedRenderer.Rule(minor, label="other contours", filterExp="ELSE"))
    contours_layer.setRenderer(QgsRuleBasedRenderer(root_rule))
    label_settings = QgsPalLayerSettings()
    label_settings.fieldName = "elev"
    label_settings.placement = QgsPalLayerSettings.Line
    label_format = QgsTextFormat()
    label_format.setSize(7)
    label_settings.setFormat(label_format)
    contours_layer.setLabeling(QgsVectorLayerSimpleLabeling(label_settings))
    contours_layer.setLabelsEnabled(True)
    project.addMapLayer(contours_layer)

for azimuth, altitude in ((135, 30), (135, 60), (225, 30), (225, 60)):
    raster_path = os.path.join(root, "04_analysis", f"SHD_{azimuth}_{altitude}.tif")
    if not os.path.exists(raster_path):
        continue
    raster = QgsRasterLayer(raster_path, f"SHD_{azimuth}_{altitude}", "gdal")
    if not raster.isValid():
        continue
    raster.setOpacity(0.4)
    raster.setBlendMode(QPainter.CompositionMode_Multiply)
    project.addMapLayer(raster)
    if (azimuth, altitude) != (135, 30):
        project.layerTreeRoot().findLayer(raster.id()).setItemVisibilityChecked(False)

flow_path = os.path.join(root, "04_analysis", "flow_accumulation_log.tif")
if os.path.exists(flow_path):
    flow_layer = QgsRasterLayer(flow_path, "flow_accumulation log", "gdal")
    if flow_layer.isValid():
        shader = QgsRasterShader()
        ramp = QgsColorRampShader()
        ramp.setColorRampType(QgsColorRampShader.Interpolated)
        ramp.setColorRampItemList(
            [
                QgsColorRampShader.ColorRampItem(0, QColor(255, 255, 255, 0)),
                QgsColorRampShader.ColorRampItem(64, QColor(185, 211, 200, 180)),
                QgsColorRampShader.ColorRampItem(160, QColor(111, 165, 160, 220)),
                QgsColorRampShader.ColorRampItem(255, QColor(47, 107, 143, 255)),
            ]
        )
        shader.setRasterShaderFunction(ramp)
        flow_layer.setRenderer(QgsSingleBandPseudoColorRenderer(flow_layer.dataProvider(), 1, shader))
        project.addMapLayer(flow_layer)
        project.layerTreeRoot().findLayer(flow_layer.id()).setItemVisibilityChecked(False)

assert project.write(out), "Could not write project"
print("PROJECT WRITTEN:", out)
print("LAYER COUNT:", len(project.mapLayers()))


# ---------------- Layouts and export ----------------
"""Stage 10 + 11: numbered synthesis overlay and twelve A2 presentation sheets.

Run with the OSGeo4W Python and QT_QPA_PLATFORM=offscreen. The script reads the
user's working project, adds the Stage 10 synthesis layers, builds twelve print
layouts, exports PDF (300 dpi) and PNG previews, then writes the project back.

Evidence rules:
  * Only measured geometry and locally produced analysis are presented as facts.
  * Brief-level statements are labelled unverified and never used as standards.
  * Stage 9 is skipped; no silt lines, levels, SPL, vegetation or floor counts
    are invented. Sheets that would have needed them are replaced by sheets
    grounded in the work actually built.
"""

import csv
import os
import shutil
import textwrap

from board_framing import BOARD, BOARD_CAVEAT, BOARD_KICKER, REGISTER_ROWS

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor, QFont, QFontDatabase
from qgis.core import (
    Qgis,
    QgsApplication,
    QgsCoordinateReferenceSystem,
    QgsFillSymbol,
    QgsLayoutExporter,
    QgsLayoutItemLabel,
    QgsLayoutItemMap,
    QgsLayoutItemPicture,
    QgsLayoutItemShape,
    QgsLayoutMeasurement,
    QgsLayoutPoint,
    QgsLayoutSize,
    QgsMarkerSymbol,
    QgsPalLayerSettings,
    QgsPrintLayout,
    QgsProject,
    QgsRectangle,
    QgsRuleBasedRenderer,
    QgsTextFormat,
    QgsUnitTypes,
    QgsVectorLayer,
    QgsVectorLayerSimpleLabeling,
)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECT_IN = os.path.join(ROOT, "05_survey", "placement_check.qgz")
OUT = os.path.join(ROOT, "08_layouts")
PREVIEWS = os.path.join(OUT, "previews")
ASSETS = os.path.join(OUT, "assets")
ARCHIVE = os.path.join(ROOT, "09_archive")
CONSTRAINTS = os.path.join(ROOT, "06_design", "constraints.gpkg")
WINDROSE = os.path.join(ROOT, "04_analysis", "WD_windrose.svg")
MATRIX = os.path.join(ROOT, "01_field", "matrix.csv")

for folder in (OUT, PREVIEWS, ASSETS, ARCHIVE):
    os.makedirs(folder, exist_ok=True)

# --------------------------------------------------------------------------
# Headless QGIS. Qt's offscreen plugin has no font database, so the four
# project fonts are registered from their Windows TTF files before any text
# item is created. Inter / Archivo / IBM Plex Mono are not installed on this
# machine; Arial and Consolas are the documented substitutions.
# --------------------------------------------------------------------------
for font_path in (
    r"C:\Windows\Fonts\arial.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
    r"C:\Windows\Fonts\consola.ttf",
    r"C:\Windows\Fonts\consolab.ttf",
):
    QFontDatabase.addApplicationFont(font_path)

FONT_HEAD = "Arial"
FONT_DATA = "Consolas"

# --------------------------------------------------------------------------
# Grid: A2 landscape, 12 x 8, 10 mm gutters, 15 mm margins, 4 mm baseline.
# --------------------------------------------------------------------------
PW, PH = 594.0, 420.0
MARGIN, GUTTER = 15.0, 10.0
COLS, ROWS = 12, 8
CW = (PW - 2 * MARGIN - (COLS - 1) * GUTTER) / COLS   # 37.833 mm
RH = (PH - 2 * MARGIN - (ROWS - 1) * GUTTER) / ROWS   # 40.000 mm

MM = QgsUnitTypes.LayoutMillimeters


def cx(col):
    return MARGIN + (col - 1) * (CW + GUTTER)


def cw(cols):
    return cols * CW + (cols - 1) * GUTTER


def ry(row):
    return MARGIN + (row - 1) * (RH + GUTTER)


def rh(rows):
    return rows * RH + (rows - 1) * GUTTER


VIS_X, VIS_Y, VIS_W, VIS_H = cx(1), ry(2), cw(8), rh(6)
ANN_X, ANN_W = cx(9), cw(3)
PANEL_X, PANEL_W, PANEL_Y, PANEL_H = cx(9), cw(4), ry(4), rh(4)
FOOT_RULE_Y = ry(8)

# Shared diagnostics palette: the twelve sheets and the geospatial atlas use
# the same paper, ink, muted text, rule and accent values so the set reads as
# one document family.
INK = QColor("#15181C")
MID = QColor("#5B6472")        # muted text
LIGHT = QColor("#D5D9DF")      # rules and frames
PAPER = QColor("#FAF8F4")      # warm page stock
PANEL = QColor("#FFFFFF")      # map and card surfaces
WASH = QColor("#F1EEE8")
ORANGE = QColor("#C2642F")     # design moves and opportunities
BLUE = QColor("#2F6B8F")       # hydrology only
RED = QColor("#B23A2B")        # constraints and hazards (atlas accent)
YELLOW = QColor("#C98A2E")     # sun only

# Plot centre from the measured six-vertex boundary.
PCX, PCY = {{MAP_CX}}, {{MAP_CY}}
CRS = QgsCoordinateReferenceSystem("EPSG:32631")

# --------------------------------------------------------------------------
# North arrow asset.
# --------------------------------------------------------------------------
NORTH_SVG = os.path.join(ASSETS, "north_arrow.svg")
with open(NORTH_SVG, "w", encoding="utf-8") as handle:
    handle.write(
        '<svg xmlns="http://www.w3.org/2000/svg" width="30" height="40" '
        'viewBox="0 0 30 40">'
        '<polygon points="15,2 22,28 15,22 8,28" fill="#15181C"/>'
        '<text x="15" y="38" text-anchor="middle" font-family="Arial" '
        'font-size="10" font-weight="bold" fill="#15181C">N</text></svg>'
    )

# --------------------------------------------------------------------------
# Project setup.
# --------------------------------------------------------------------------
backup = os.path.join(ARCHIVE, "placement_check_before_stage10.qgz")
if not os.path.exists(backup):
    shutil.copy2(PROJECT_IN, backup)

project = QgsProject()
assert project.read(PROJECT_IN), "Could not read placement_check.qgz"
project.setCrs(CRS)
project.setFilePathStorage(Qgis.FilePathType.Relative)


def by_name(fragment):
    for layer in project.mapLayers().values():
        if fragment == layer.name() or fragment in layer.name():
            return layer
    return None


L = {
    "ctx": by_name("CTX_buildings"),
    "plot": by_name("PLOT_boundary"),
    "foot": by_name("BUILDABLE"),
    "cont": by_name("contours_utm31"),
    "flow": by_name("flow_accumulation"),
    "shd135_30": by_name("SHD_135_30"),
    "shd135_60": by_name("SHD_135_60"),
    "shd225_30": by_name("SHD_225_30"),
    "shd225_60": by_name("SHD_225_60"),
}
for key in ("ctx", "plot", "foot"):
    assert L.get(key) is not None and L[key].isValid(), f"Missing project layer: {key}"


def style_badges(layer, colour):
    """Numbered circular badges for the synthesis points."""
    root = QgsRuleBasedRenderer.Rule(None)
    sym = QgsMarkerSymbol.createSimple(
        {
            "name": "circle",
            "size": "6.5",
            "size_unit": "MM",
            "color": "255,255,255,255",
            "outline_color": f"{colour.red()},{colour.green()},{colour.blue()},255",
            "outline_width": "0.9",
            "outline_width_unit": "MM",
            "outline_style": "solid",
        }
    )
    root.appendChild(QgsRuleBasedRenderer.Rule(sym, label="numbered points"))
    layer.setRenderer(QgsRuleBasedRenderer(root))

    settings = QgsPalLayerSettings()
    settings.fieldName = "id"
    settings.placement = QgsPalLayerSettings.Placement.OverPoint
    settings.quadOffset = QgsPalLayerSettings.QuadrantPosition.Over
    fmt = QgsTextFormat()
    font = QFont(FONT_HEAD, 8)
    font.setBold(True)
    fmt.setFont(font)
    fmt.setSize(8)
    fmt.setColor(INK)
    settings.setFormat(fmt)
    layer.setLabeling(QgsVectorLayerSimpleLabeling(settings))
    layer.setLabelsEnabled(True)


def add_synthesis_layer(name, subset, colour):
    existing = by_name(name)
    if existing is not None:
        return existing
    layer = QgsVectorLayer(CONSTRAINTS, name, "ogr")
    assert layer.isValid(), f"Could not load {CONSTRAINTS}"
    if subset:
        layer.setSubsetString(subset)
    style_badges(layer, ORANGE if colour == "opportunity" else RED)
    project.addMapLayer(layer)
    return layer


# All ten points, plus two filtered copies used by the two list sheets.
all_points = add_synthesis_layer("SYN_all numbered", "", "all")
red_points = add_synthesis_layer("SYN_constraints red", "\"kind\" = 'constraint'", "constraint")
orange_points = add_synthesis_layer("SYN_opportunities orange", "\"kind\" = 'opportunity'", "opportunity")
# Rule-based colouring on the combined layer: red constraints, orange opportunities.
combined_root = QgsRuleBasedRenderer.Rule(None)
for kind, colour in (("constraint", RED), ("opportunity", ORANGE)):
    sym = QgsMarkerSymbol.createSimple(
        {
            "name": "circle",
            "size": "6.5",
            "size_unit": "MM",
            "color": "255,255,255,255",
            "outline_color": f"{colour.red()},{colour.green()},{colour.blue()},255",
            "outline_width": "0.9",
            "outline_width_unit": "MM",
            "outline_style": "solid",
        }
    )
    combined_root.appendChild(
        QgsRuleBasedRenderer.Rule(sym, label=kind, filterExp=f"\"kind\" = '{kind}'")
    )
all_points.setRenderer(QgsRuleBasedRenderer(combined_root))
settings = QgsPalLayerSettings()
settings.fieldName = "id"
settings.placement = QgsPalLayerSettings.Placement.OverPoint
settings.quadOffset = QgsPalLayerSettings.QuadrantPosition.Over
fmt = QgsTextFormat()
font = QFont(FONT_HEAD, 8)
font.setBold(True)
fmt.setFont(font)
fmt.setSize(8)
fmt.setColor(INK)
settings.setFormat(fmt)
all_points.setLabeling(QgsVectorLayerSimpleLabeling(settings))
all_points.setLabelsEnabled(True)

L["all"] = all_points
L["red"] = red_points
L["orange"] = orange_points
for key in ("all", "red", "orange"):
    assert L[key] is not None and L[key].isValid(), f"Missing project layer: {key}"

# Hide the two filtered copies in the main layer tree; print layouts still use
# them explicitly through setLayers().
for layer in (red_points, orange_points):
    node = project.layerTreeRoot().findLayer(layer.id())
    if node is not None:
        node.setItemVisibilityChecked(False)

# Confidence statistics for sheet 03.
confidences = [
    float(feature["confidence"])
    for feature in L["ctx"].getFeatures()
    if feature["confidence"] is not None
]
if confidences:
    CONF_MIN, CONF_MAX = min(confidences), max(confidences)
    CONF_MEAN = sum(confidences) / len(confidences)
else:
    CONF_MIN = CONF_MAX = CONF_MEAN = 0.0

with open(MATRIX, newline="", encoding="utf-8") as handle:
    reader = csv.DictReader(handle)
    MATRIX_ROWS = list(reader)
    assert reader.fieldnames == ["id", "kind", "finding", "evidence", "design_move", "sheet"]
assert len(MATRIX_ROWS) == 10, "Expected ten design response rows"
for row in MATRIX_ROWS:
    assert None not in row, "matrix.csv has an unquoted comma (extra columns)"
    assert len(row["sheet"]) == 2 and row["sheet"].isdigit(), "sheet must be 01-12"

# --------------------------------------------------------------------------
# Layout item helpers.
# --------------------------------------------------------------------------


def add_rect(layout, x, y, w, h, fill, outline=None, outline_w=0.2):
    shape = QgsLayoutItemShape(layout)
    shape.setShapeType(QgsLayoutItemShape.Rectangle)
    spec = {
        "color": f"{fill.red()},{fill.green()},{fill.blue()},{fill.alpha()}",
        "style": "solid",
    }
    if outline is None:
        spec["outline_style"] = "no"
    else:
        spec["outline_color"] = (
            f"{outline.red()},{outline.green()},{outline.blue()},{outline.alpha()}"
        )
        spec["outline_width"] = str(outline_w)
        spec["outline_width_unit"] = "MM"
        spec["outline_style"] = "solid"
    shape.setSymbol(QgsFillSymbol.createSimple(spec))
    shape.attemptMove(QgsLayoutPoint(x, y, MM))
    shape.attemptResize(QgsLayoutSize(w, h, MM))
    layout.addLayoutItem(shape)
    return shape


def add_label(
    layout,
    text,
    x,
    y,
    w,
    h,
    size=9,
    colour=INK,
    bold=False,
    mono=False,
    halign=Qt.AlignLeft,
    valign=Qt.AlignTop,
    track=0.0,
):
    item = QgsLayoutItemLabel(layout)
    item.setText(text)
    fmt = QgsTextFormat()
    font = QFont(FONT_DATA if mono else FONT_HEAD, int(size) if isinstance(size, float) else size)
    font.setBold(bold)
    if track:
        # Letter-spaced capitals for panel headings, as on the atlas pages.
        font.setLetterSpacing(QFont.AbsoluteSpacing, track)
    fmt.setFont(font)
    fmt.setSize(size)
    fmt.setColor(colour)
    item.setTextFormat(fmt)
    item.setHAlign(halign)
    item.setVAlign(valign)
    item.setMargin(0)
    item.attemptMove(QgsLayoutPoint(x, y, MM))
    item.attemptResize(QgsLayoutSize(w, h, MM))
    layout.addLayoutItem(item)
    return item


def add_picture(layout, path, x, y, w, h):
    picture = QgsLayoutItemPicture(layout)
    picture.setPicturePath(path)
    picture.setResizeMode(QgsLayoutItemPicture.Zoom)
    picture.attemptMove(QgsLayoutPoint(x, y, MM))
    picture.attemptResize(QgsLayoutSize(w, h, MM))
    layout.addLayoutItem(picture)
    return picture


def extent_for(height_m, w_mm, h_mm, centre_x=PCX, centre_y=PCY):
    width_m = height_m * w_mm / h_mm
    return QgsRectangle(
        centre_x - width_m / 2,
        centre_y - height_m / 2,
        centre_x + width_m / 2,
        centre_y + height_m / 2,
    )


def add_map(layout, keys, x, y, w, h, height_m, caption=None, background=PANEL):
    """Map panel as a white card on the paper stock, framed by a hairline.

    Matches the atlas map panels: the default surface is the white panel
    colour, not the warm page stock, so every map sits as a card.
    """
    item = QgsLayoutItemMap(layout)
    item.attemptMove(QgsLayoutPoint(x, y, MM))
    item.attemptResize(QgsLayoutSize(w, h, MM))
    item.setCrs(CRS)
    item.setLayers([L[key] for key in keys if L.get(key) is not None])
    item.setKeepLayerSet(True)
    item.setExtent(extent_for(height_m, w, h))
    item.setBackgroundEnabled(True)
    item.setBackgroundColor(background)
    item.setFrameEnabled(True)
    item.setFrameStrokeColor(LIGHT)
    item.setFrameStrokeWidth(QgsLayoutMeasurement(0.3))
    layout.addLayoutItem(item)
    if caption:
        add_label(
            layout, caption, x, y + h + 3, w, 7, 6.6, MID
        )
    return item


def add_visual_notice(layout, text):
    add_rect(
        layout, VIS_X + 8, VIS_Y + VIS_H * 0.38, VIS_W - 16, 26,
        QColor(255, 255, 255, 235), LIGHT, 0.3,
    )
    add_label(
        layout, text, VIS_X + 8, VIS_Y + VIS_H * 0.38 + 5, VIS_W - 16, 16,
        14, MID, bold=True, halign=Qt.AlignHCenter,
    )


def nice_distance(scale, target_mm=42.0):
    candidates = (1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000)
    best = min(candidates, key=lambda v: abs(v * 1000.0 / scale - target_mm))
    return best, best * 1000.0 / scale


def add_scale_bar(layout, scale, x=15.0, y=376.0):
    if not scale or scale <= 0:
        add_label(layout, "NOT TO SCALE", x, y + 4, 140, 8, 6.6, MID, mono=True)
        return
    distance, segment = nice_distance(scale)
    add_label(layout, "0", x, y, 12, 7, 6.6, MID, mono=True)
    add_label(layout, f"{distance}", x + segment - 6, y, 16, 7, 6.6, MID, mono=True)
    add_label(layout, f"{distance * 2} m", x + 2 * segment - 8, y, 24, 7, 6.6, MID, mono=True)
    add_rect(layout, x, y + 8, segment, 3.0, INK, LIGHT, 0.2)
    add_rect(layout, x + segment, y + 8, segment, 3.0, PANEL, LIGHT, 0.2)


def add_title_block(layout, sheet, scale):
    """Formal drawing title block, identical position on every sheet.

    Styled as a white card on the paper stock, matching the atlas cards.
    """
    x, y, w, h = PANEL_X, 370.0, PANEL_W, 35.0
    add_rect(layout, x, y, w, h, PANEL, LIGHT, 0.25)
    scale_text = f"1:{round(scale):,} @ A2" if scale and scale > 0 else "AS NOTED / NTS"
    lines = [
        f"{{PREFIX}}-{sheet['n']:02d}   {sheet['section']}",
        "PROJECT  {{SITE_NAME}}",
        "{{SITE_LINE}}",
        f"SCALE    {scale_text}   CRS EPSG:32631",
        "DATE     28 NOV 2026   REV  P01",
        "STATUS   PRELIMINARY - NOT FOR CONSTRUCTION",
        "ISSUED   FOR REGULATORY PRELIMINARY REVIEW",
    ]
    add_label(layout, "\n".join(lines), x + 3, y + 3, w - 6, h - 6, 6.5, INK, mono=True)


def add_chrome(layout, sheet, scale=None):
    """Title, annotation cards, fixed furniture and footer rule.

    Typography, rules and surfaces follow the geospatial atlas: warm paper
    stock, white cards with a hairline frame, letter-spaced capital headings,
    an ink rule under the header and a hairline above the footer.

    The page background is set on the page item, so no full-page shape is
    added here: layout items are drawn in insertion order and a background
    shape added at this point would cover the visual built before
    add_chrome() is called. The two right-hand cards are added first so the
    labels below sit on top of them.
    """
    # Right-hand cards, columns 9-12: white panels on the paper stock.
    add_rect(layout, ANN_X - 3, 12, ANN_W + 6, 49, PANEL, LIGHT, 0.25)
    add_rect(layout, PANEL_X - 3, 64, PANEL_W + 3, 76, PANEL, LIGHT, 0.25)
    add_rect(layout, PANEL_X - 3, 143, PANEL_W + 3, 215, PANEL, LIGHT, 0.25)

    # Project kicker, drawing title and the sheet's claim (atlas header).
    add_label(layout, BOARD_KICKER, cx(1), 15, cw(8), 7, 7.5, MID, track=0.5)
    add_label(layout, sheet["title"], cx(1), 24, cw(8), 20, 25, INK, bold=True)
    add_label(layout, sheet["eyebrow"], cx(1), 46, cw(8), 8, 9.5, MID)

    # North arrow and preliminary stamp, column 12 row 1: fixed furniture.
    add_picture(layout, NORTH_SVG, cx(12), 15, CW, 32)
    add_label(
        layout, "PRELIMINARY", cx(12), 47, CW, 7, 7, RED, bold=True,
        track=0.8, halign=Qt.AlignHCenter,
    )

    # Design response, columns 9-11 rows 1-3. Always the warm accent,
    # regardless of the subject accent.
    add_label(layout, "DESIGN RESPONSE", ANN_X, 15, ANN_W, 8, 10.5, ORANGE, bold=True, track=1.0)
    add_rect(layout, ANN_X, 24, ANN_W, 0.4, ORANGE)
    move_text = "\n".join(textwrap.wrap(sheet["move"], width=46))
    add_label(layout, move_text, ANN_X, 28, ANN_W, 36, 9, INK)

    # Key figures, columns 9-12: four atlas-style metric cards.
    add_label(layout, "KEY FIGURES", PANEL_X, 67, PANEL_W, 8, 10.5, MID, bold=True, track=1.0)
    add_rect(layout, PANEL_X, 76, PANEL_W, 0.4, LIGHT)
    card_w = (PANEL_W - 4.0) / 2.0
    for index, figure in enumerate((sheet.get("figures") or [])[:4]):
        col, row = index % 2, index // 2
        fx = PANEL_X + col * (card_w + 4.0)
        fy = 80 + row * 30.0
        add_rect(layout, fx, fy, card_w, 26, PANEL, LIGHT, 0.25)
        add_label(layout, figure["label"], fx + 3, fy + 3, card_w - 6, 5, 6.2, MID, bold=True, track=0.7)
        add_label(layout, figure["value"], fx + 3, fy + 9.5, card_w - 6, 9, 14.5, INK, bold=True)
        if figure.get("note"):
            add_label(layout, figure["note"], fx + 3, fy + 19, card_w - 6, 5, 6.2, MID)

    # Notes card, columns 9-12: basis of assessment, then the sheet panel.
    add_label(layout, "BASIS OF ASSESSMENT", PANEL_X, 146, PANEL_W, 8, 10.5, MID, bold=True, track=1.0)
    add_rect(layout, PANEL_X, 155, PANEL_W, 0.4, LIGHT)
    add_label(
        layout,
        "\n".join(sheet["evidence"]),
        PANEL_X,
        159,
        PANEL_W,
        38,
        7.5,
        MID,
        mono=True,
    )
    add_label(layout, sheet["panel_title"], PANEL_X, 201, PANEL_W, 8, 10.5, MID, bold=True, track=1.0)
    add_rect(layout, PANEL_X, 210, PANEL_W, 0.4, LIGHT)
    panel_text = "\n".join(sheet["panel"] + ["", "DATA SOURCES"] + sheet["sources"])
    add_label(
        layout,
        panel_text,
        PANEL_X,
        214,
        PANEL_W,
        140,
        7.5,
        MID,
        mono=True,
    )

    # Ink rule under the header, hairline above the footer (atlas rules).
    add_rect(layout, cx(1), 58, cw(12), 0.45, INK)
    add_rect(layout, cx(1), FOOT_RULE_Y, cw(12), 0.3, LIGHT)

    # Fixed furniture: scale bar, sheet number, formal title block, caveat.
    add_scale_bar(layout, scale)
    add_label(
        layout,
        f"SHEET {sheet['n']:02d} / 12",
        247,
        386,
        100,
        10,
        8,
        MID,
        bold=True,
        halign=Qt.AlignHCenter,
    )
    add_title_block(layout, sheet, scale)
    add_label(layout, BOARD_CAVEAT, cx(1), 402, cw(6), 7, 6.6, MID, track=0.2)


def add_rows(layout, rows, y0, row_h, x=VIS_X, w=VIS_W, accent=INK):
    """Large typographic table inside the visual area."""
    for index, (number, heading, body, move) in enumerate(rows):
        y = y0 + index * row_h
        add_rect(layout, x, y, w, 0.3, LIGHT)
        add_label(layout, f"{number:02d}", x, y + 2, 16, 8, 12, accent, bold=True, mono=True)
        add_label(layout, heading, x + 20, y + 2, w - 26, 7, 9, INK, bold=True)
        add_label(layout, body, x + 20, y + 11, w - 26, 7, 7, MID, mono=True)
        add_label(layout, move, x + 20, y + 19, w - 26, 8, 8, accent)


# --------------------------------------------------------------------------
# Sheet content. Twelve claims, one per sheet. The brief's Section 6 order is
# kept as the spine wherever the built evidence supports it; sheets that needed
# Stage 9 field data are replaced by evidence-based sheets rather than filled
# with invented measurements. See 01_field/sheet_index.md.
# --------------------------------------------------------------------------
COMMON_SRC = [
    "SOURCE  Rhino DXF A-SITE-BNDY / A-SITE-BLDG",
    "        QGIS 3 / GDAL / GRASS  |  EPSG:32631",
    "VERIFY  measured plot + locally derived analysis",
]


def src(*extra):
    return list(extra) + COMMON_SRC


SHEETS = [
    {
        "n": 1,
        "title": "This is where it is.",
        "eyebrow": "01  /  LOCATION AT THREE SCALES",
        "accent": INK,
        "move": "No move yet. Establish the measured plot before reading anything else.",
        "evidence": [
            "NW fence corner supplied by user:",
            "{{ANCHOR_DISPLAY}}",
            "Six-vertex plot from Rhino DXF.",
            "Context from Open Buildings v3.",
        ],
        "panel_title": "THREE EXTENTS",
        "panel": [
            "A  250 m  district context",
            "B   76 m  street and plots",
            "C   26 m  the plot itself",
            "",
            "PLOT  9.40 m frontage",
            "      18.40 m depth",
            "      6 vertices",
            "",
            "Imagery is not survey control:",
            "the measured boundary wins.",
        ],
        "sources": src("        Open Buildings v3 (conf >= 0.75)"),
        "visual": "three_scales",
    },
    {
        "n": 2,
        "title": "This is how dense it is.",
        "eyebrow": "02  /  FIGURE-GROUND AT 1:500",
        "accent": ORANGE,
        "move": "Build to the measured east edge; keep the measured 1.54 m west strip open.",
        "evidence": [
            "479 neighbouring footprints,",
            "clipped to a 250 m plot buffer.",
            "Confidence 0.7505 - 0.9527.",
            "Source: Google Open Buildings v3.",
        ],
        "panel_title": "CONTEXT COUNTS",
        "panel": [
            "FOOTPRINTS MAPPED        479",
            "CONFIDENCE MIN         0.7505",
            "CONFIDENCE MAX         0.9527",
            f"CONFIDENCE MEAN        {CONF_MEAN:.4f}",
            "CLIP BUFFER            250 m",
            "",
            "FLOOR COUNTS           NOT COLLECTED",
            "FIELD VISIT            NOT DONE",
            "",
            "Footprints are outlines only.",
            "No height or use is implied.",
        ],
        "sources": src("        Google Open Buildings v3, cell 103"),
        "visual": "density",
    },
    {
        "n": 3,
        "title": "This is what we know about the neighbours.",
        "eyebrow": "03  /  FOOTPRINT CONFIDENCE",
        "accent": INK,
        "move": "Keep overlooking and screening as a site-visit decision. Do not fix screens from outlines.",
        "evidence": [
            "Open Buildings gives footprints and",
            "confidence, not storey heights.",
            "The brief's height / view-cone sheet",
            "cannot be built without Stage 9.",
        ],
        "panel_title": "WHAT IS / IS NOT KNOWN",
        "panel": [
            "KNOWN",
            "  outline geometry        479",
            f"  confidence min          {CONF_MIN:.4f}",
            f"  confidence max          {CONF_MAX:.4f}",
            "",
            "NOT COLLECTED",
            "  floor counts",
            "  balcony / window heights",
            "  overlooking view cones",
            "  four adjoining plots",
            "",
            "Stage 9 deliberately excluded.",
        ],
        "sources": src("        Google Open Buildings v3, cell 103"),
        "visual": "density",
    },
    {
        "n": 4,
        "title": "This is the ground.",
        "eyebrow": "04  /  ONE-METRE CONTOURS",
        "accent": INK,
        "move": "Use a single-level ground plane. Reserve cut and fill for threshold adjustments only.",
        "evidence": [
            "12 clipped contour segments.",
            "Elevations 20-29 m, 1 m interval.",
            "From Z values in the UTM31N DXF.",
            "Spurious Z=0 feature excluded.",
        ],
        "panel_title": "ELEVATION LADDER (m)",
        "panel": [
            "29  ----------------",
            "28  ----------------",
            "27  ----------------",
            "26  ----------------",
            "25  ----------------",
            "24  ----------------",
            "23  ----------------",
            "22  ----------------",
            "21  ----------------",
            "20  ----------------",
            "",
            "No sharp change across the site.",
            "No field level book was taken.",
        ],
        "sources": src("        {{CONTOUR_LABEL}}"),
        "visual": "contours",
    },
    {
        "n": 5,
        "title": "This is where water goes - indicative.",
        "eyebrow": "05  /  FLOW ON A 30 M DEM",
        "accent": BLUE,
        "move": "Treat any basement as tanked with a sump. Verify static water level before committing.",
        "evidence": [
            "GRASS r.fill.dir + r.watershed.",
            "DEM is 11 x 9 pixels at 30 m.",
            "Nominal only: cannot resolve a",
            "9 m plot. Flood mechanism is from",
            "the brief and is UNVERIFIED.",
        ],
        "panel_title": "HYDROLOGY STATUS",
        "panel": [
            "FLOW ACCUMULATION    NOMINAL",
            "DEM RESOLUTION       30 m",
            "DEM SIZE             11 x 9 px",
            "PLOT WIDTH           9.40 m",
            "",
            "NOT COLLECTED",
            "  silt-line heights",
            "  flood dates / levels",
            "  borehole water level",
            "  finished-floor datum",
            "",
            "Brief: Ogun/Oyan backwater +",
            "lagoon tidal backup. Unverified.",
        ],
        "sources": src("        GRASS 8.4 on OpenTopography DEM"),
        "visual": "water",
    },
    {
        "n": 6,
        "title": "This is the sun - indicative.",
        "eyebrow": "06  /  FOUR HILLSHADES",
        "accent": YELLOW,
        "move": "Give the east and west facades vertical fins and deep reveals; do not overhang the north and south.",
        "evidence": [
            "Four gdaldem hillshades:",
            "azimuth 135 / 225 degrees,",
            "altitude 30 / 60 degrees.",
            "Same 30 m DEM: nominal only.",
            "E/W thermal claim is from the",
            "brief and is UNVERIFIED.",
        ],
        "panel_title": "SUN STUDY STATUS",
        "panel": [
            "SHD_135_30   AZ 135  ALT 30",
            "SHD_135_60   AZ 135  ALT 60",
            "SHD_225_30   AZ 225  ALT 30",
            "SHD_225_60   AZ 225  ALT 60",
            "",
            "Raster opacity       40%",
            "Blend mode           multiply",
            "",
            "NOT COLLECTED",
            "  08:00 / 12:00 / 16:00 photos",
            "  shadow direction on site",
            "",
            "No brief solar angles are used",
            "as design standards here.",
        ],
        "sources": src("        gdaldem hillshade on DEM_utm31_30m.tif"),
        "visual": "sun",
    },
    {
        "n": 7,
        "title": "This is the wind.",
        "eyebrow": "07  /  2015-2025 HOURLY ARCHIVE",
        "accent": INK,
        "move": "Place low inlets on the south-west edge and high outlets on the north-east edge.",
        "evidence": [
            "Open-Meteo hourly archive.",
            "96,432 valid hourly records.",
            "Mean 8.86 km/h; calm 0.37%.",
            "Prevailing sector 225 deg (SW).",
            "Climate grid point is district",
            "scale, not the plot itself.",
        ],
        "panel_title": "WIND STATISTICS",
        "panel": [
            "PERIOD          2015 - 2025",
            "HOURS               96,432",
            "MEAN SPEED        8.86 km/h",
            "CALM (< 1 km/h)      0.37 %",
            "PREVAILING       225 deg SW",
            "SECTORS                 16",
            "",
            "SOURCE GRID  WITHHELD N / WITHHELD E",
            "REQUESTED    WITHHELD N / WITHHELD E",
            "",
            "Ventusky animation deliberately",
            "excluded (no plot-level zoom).",
        ],
        "sources": src("        Open-Meteo archive API, 10 m wind"),
        "visual": "wind",
    },
    {
        "n": 8,
        "title": "This is what you can build.",
        "eyebrow": "08  /  THE MEASURED FOOTPRINT",
        "accent": ORANGE,
        "move": "Keep the entry and service core on one edge. Keep the rear as a drainage/service strip.",
        "evidence": [
            "DXF layer A-SITE-BLDG.",
            "Footprint 7.86 x 11.36 m.",
            "Front clearance 5.80 m.",
            "Rear clearance 1.24 m.",
            "West strip 1.54 m.",
            "No regulatory setbacks applied.",
        ],
        "panel_title": "MEASURED DIMENSIONS",
        "panel": [
            "PLOT FRONTAGE          9.40 m",
            "PLOT DEPTH            18.40 m",
            "PLOT VERTICES              6",
            "FOOTPRINT WIDTH        7.86 m",
            "FOOTPRINT DEPTH       11.36 m",
            "FRONT CLEARANCE        5.80 m",
            "REAR CLEARANCE         1.24 m",
            "WEST STRIP             1.54 m",
            "",
            "The withdrawn 6 / 3 / 3 m",
            "setbacks are NOT reinstated.",
        ],
        "sources": src("        Rhino DXF A-SITE-BLDG + A-SITE-BNDY"),
        "visual": "envelope",
    },
    {
        "n": 9,
        "title": "These are the constraints.",
        "eyebrow": "09  /  FIVE NUMBERED CONSTRAINTS",
        "accent": RED,
        "move": "Each number on the plan is a measured, derived or explicitly unverified constraint.",
        "evidence": [
            "Points 1-5 in 06_design/constraints.gpkg",
            "and 01_field/matrix.csv.",
            "Red = constraint, orange = opportunity.",
            "Brief-level items are labelled",
            "unverified, never measured facts.",
        ],
        "panel_title": "CONSTRAINT REGISTER",
        "panel": [
            "01  9.40 m frontage       measured",
            "02  E facade low sun      brief",
            "03  1.24 m rear           measured",
            "04  water table           unverified",
            "05  regional flood        unverified",
            "",
            "STATUS KEY",
            "  measured   from the DXF",
            "  derived    from our analysis",
            "  unverified brief narrative",
            "",
            "Design moves are in matrix.csv.",
        ],
        "sources": src("        06_design/constraints.gpkg + matrix.csv"),
        "visual": "badges_red",
    },
    {
        "n": 10,
        "title": "These are the opportunities.",
        "eyebrow": "10  /  FIVE NUMBERED OPPORTUNITIES",
        "accent": ORANGE,
        "move": "Each number is a design opening that follows from the evidence already built.",
        "evidence": [
            "Points 6-10 in 06_design/constraints.gpkg",
            "and 01_field/matrix.csv.",
            "Openings are paired with the",
            "constraints on sheet 09.",
        ],
        "panel_title": "OPPORTUNITY REGISTER",
        "panel": [
            "06  5.80 m front setback   measured",
            "07  SW prevailing wind      derived",
            "08  1 m contours 20-29 m   derived",
            "09  479 mapped neighbours   derived",
            "10  1.54 m west strip       measured",
            "",
            "STATUS KEY",
            "  measured   from the DXF",
            "  derived    from our analysis",
            "  floors / overlooking: not collected",
            "",
            "Design moves are in matrix.csv.",
        ],
        "sources": src("        06_design/constraints.gpkg + matrix.csv"),
        "visual": "badges_orange",
    },
    {
        "n": 11,
        "title": "This is what was actually built.",
        "eyebrow": "11  /  EVIDENCE REGISTER",
        "accent": INK,
        "move": "Discuss the built evidence only. Anything not measured is named as a gap, not guessed.",
        "evidence": [
            "Stages 0-8 and 10-11 completed.",
            "Stage 9 field work excluded by",
            "the user. Ventusky excluded.",
            "Brief numbers not reinstated.",
        ],
        "panel_title": "EXCLUSIONS / GAPS",
        "panel": [
            "EXCLUDED BY DECISION",
            "  Stage 9 field evidence",
            "  Ventusky animation",
            "  brief 6/3/3 setbacks",
            "  3 m airspace line",
            "",
            "STILL OPEN",
            "  floor counts",
            "  silt lines / levels",
            "  SPL readings / trees",
            "  phone GNSS +/- 30 m",
            "  finer DEM",
        ],
        "sources": src("        01_field/decision_log.md + stage_status.md"),
        "visual": "register",
    },
    {
        "n": 12,
        "title": "This is the response.",
        "eyebrow": "12  /  FINDING TO DESIGN MOVE",
        "accent": ORANGE,
        "move": "Every move traces to a numbered finding. None of it is taste.",
        "evidence": [
            "Ten rows, five constraints and",
            "five opportunities.",
            "Full table in 01_field/matrix.csv.",
            "Sheet 09 and 10 carry the",
            "numbered plan locations.",
        ],
        "panel_title": "HOW TO READ THIS",
        "panel": [
            "LEFT   numbered finding",
            "       + evidence status",
            "RIGHT  the design move",
            "       it licenses",
            "",
            "CONSTRAINT  ->  mitigation",
            "OPPORTUNITY ->  use",
            "",
            "UNVERIFIED findings keep",
            "a verification action in",
            "the move, not a fixed value.",
            "",
            "Closes the loop from sheet 01.",
        ],
        "sources": src("        01_field/matrix.csv (10 rows)"),
        "visual": "matrix",
    },
]

# --------------------------------------------------------------------------
# Board-facing reissue: overlay formal drawing titles, technical wording and
# submission metadata. The underlying 12 sheets, graphics and grid are
# unchanged. See 03_working/board_framing.py.
# --------------------------------------------------------------------------
for sheet in SHEETS:
    sheet.update(BOARD[sheet["n"]])
    sheet["panel"] = [
        line.replace("{MEAN}", f"{CONF_MEAN:.4f}") for line in sheet["panel"]
    ]

# --------------------------------------------------------------------------
# Build one layout per sheet.
# --------------------------------------------------------------------------

# Re-runs must not accumulate duplicate layouts in the working project.
layout_manager = project.layoutManager()
for existing_layout in list(layout_manager.layouts()):
    layout_manager.removeLayout(existing_layout)

manifest = []
for sheet in SHEETS:
    number = sheet["n"]
    layout = QgsPrintLayout(project)
    layout.initializeDefaults()
    layout.setName(f"Sheet {number:02d} - {sheet['section']}")
    page = layout.pageCollection().pages()[0]
    page.setPageSize(QgsLayoutSize(PW, PH, MM))
    page.setBackgroundEnabled(True)
    page.setBackgroundColor(PAPER)

    visual = sheet["visual"]
    primary_scale = None
    primary_map = None

    if visual == "three_scales":
        left_w, right_w = cw(5), cw(3)
        small_h = (VIS_H - GUTTER) / 2
        primary_map = add_map(
            layout, ["ctx", "plot", "foot"], VIS_X, VIS_Y, left_w, VIS_H, 320.0,
            caption="A  /  250 m DISTRICT CONTEXT",
        )
        add_map(
            layout, ["ctx", "plot", "foot"], VIS_X + left_w + GUTTER, VIS_Y,
            right_w, small_h, 80.0, caption="B  /  76 m STREET",
        )
        add_map(
            layout, ["plot", "foot", "all"], VIS_X + left_w + GUTTER,
            VIS_Y + small_h + 14, right_w, small_h - 14, 26.0,
            caption="C  /  26 m PLOT",
        )

    elif visual == "density":
        primary_map = add_map(
            layout, ["ctx", "plot", "foot"], VIS_X, VIS_Y, VIS_W, VIS_H, 145.0
        )

    elif visual == "contours":
        primary_map = add_map(
            layout, ["shd135_30", "cont", "plot", "foot"],
            VIS_X, VIS_Y, VIS_W, VIS_H, 150.0
        )
        if L.get("cont") is None:
            add_visual_notice(layout, "GROUND LEVELS NOT SUPPLIED")

    elif visual == "water":
        primary_map = add_map(
            layout, ["flow", "cont", "plot", "foot"],
            VIS_X, VIS_Y, VIS_W, VIS_H, 320.0
        )
        if L.get("flow") is None:
            add_visual_notice(layout, "TERRAIN RASTERS NOT SUPPLIED")

    elif visual == "sun":
        half_w = (VIS_W - GUTTER) / 2
        half_h = (VIS_H - 14 - GUTTER) / 2
        for index, (key, caption) in enumerate(
            (
                ("shd135_30", "AZ 135  /  ALT 30"),
                ("shd135_60", "AZ 135  /  ALT 60"),
                ("shd225_30", "AZ 225  /  ALT 30"),
                ("shd225_60", "AZ 225  /  ALT 60"),
            )
        ):
            col, row = index % 2, index // 2
            x = VIS_X + col * (half_w + GUTTER)
            y = VIS_Y + row * (half_h + 14 + GUTTER)
            item = add_map(
                layout, [key, "cont", "plot", "foot"], x, y, half_w, half_h,
                320.0, caption=caption,
            )
            if primary_map is None:
                primary_map = item
        if L.get("shd135_30") is None:
            add_visual_notice(layout, "TERRAIN RASTERS NOT SUPPLIED")

    elif visual == "wind":
        add_picture(layout, WINDROSE, VIS_X + 20, VIS_Y + 4, VIS_W - 40, VIS_H - 12)
        add_label(
            layout,
            "16-SECTOR WIND ROSE  /  HOURLY 10 m RECORDS 2015-2025  /  CALM <1 km/h EXCLUDED",
            VIS_X,
            VIS_Y + VIS_H - 6,
            VIS_W,
            8,
            7,
            MID,
            mono=True,
            halign=Qt.AlignHCenter,
        )

    elif visual == "envelope":
        primary_map = add_map(
            layout, ["ctx", "plot", "foot", "all"],
            VIS_X, VIS_Y, VIS_W, VIS_H, 26.0
        )

    elif visual in ("badges_red", "badges_orange"):
        badge_key = "red" if visual == "badges_red" else "orange"
        primary_map = add_map(
            layout, ["ctx", "plot", "foot", badge_key],
            VIS_X, VIS_Y, VIS_W, VIS_H - 22, 24.0
        )
        colour = RED if badge_key == "red" else ORANGE
        add_rect(layout, VIS_X, VIS_Y + VIS_H - 14, VIS_W, 0.4, LIGHT)
        add_label(
            layout,
            f"{'CONSTRAINTS' if badge_key == 'red' else 'OPPORTUNITIES'}"
            "  /  NUMBERED ON THE MEASURED PLOT  /  REFER DESIGN RESPONSE SCHEDULE, SHEET 12",
            VIS_X,
            VIS_Y + VIS_H - 10,
            VIS_W,
            8,
            7,
            colour,
            mono=True,
        )

    elif visual == "register":
        add_rows(layout, REGISTER_ROWS, VIS_Y + 4, 47.0, accent=INK)

    elif visual == "matrix":
        matrix_rows = []
        for row in MATRIX_ROWS:
            label = "CONSTRAINT" if row["kind"] == "constraint" else "OPPORTUNITY"
            matrix_rows.append(
                (
                    int(row["id"]),
                    f"{label}  /  {row['finding']}",
                    row["evidence"],
                    row["design_move"],
                )
            )
        add_rows(layout, matrix_rows, VIS_Y + 2, 28.8, accent=ORANGE)

    if primary_map is not None:
        primary_scale = primary_map.scale()

    add_chrome(layout, sheet, scale=primary_scale)

    project.layoutManager().addLayout(layout)

    pdf_path = os.path.join(OUT, f"sheet_{number:02d}.pdf")
    pdf_settings = QgsLayoutExporter.PdfExportSettings()
    pdf_settings.dpi = 300
    pdf_settings.textRenderFormat = Qgis.TextRenderFormat.PreferText
    pdf_result = QgsLayoutExporter(layout).exportToPdf(pdf_path, pdf_settings)

    png_path = os.path.join(PREVIEWS, f"sheet_{number:02d}.png")
    image_settings = QgsLayoutExporter.ImageExportSettings()
    image_settings.dpi = 110
    png_result = QgsLayoutExporter(layout).exportToImage(png_path, image_settings)

    manifest.append(
        {
            "sheet": number,
            "title": sheet["title"],
            "claim": sheet["eyebrow"],
            "visual": visual,
            "scale_1_in": round(primary_scale) if primary_scale else "diagram",
            "pdf": pdf_path,
            "png": png_path,
            "pdf_result": int(pdf_result),
            "png_result": int(png_result),
        }
    )
    print(
        f"SHEET {number:02d}  {visual:<16} scale={primary_scale or 0:>10.0f}  "
        f"pdf={pdf_result} png={png_result}"
    )

# --------------------------------------------------------------------------
# Persist: project with layouts, manifest.
# --------------------------------------------------------------------------
assert project.write(PROJECT_IN), "Could not write placement_check.qgz"

manifest_path = os.path.join(OUT, "sheet_manifest.csv")
with open(manifest_path, "w", newline="", encoding="utf-8") as handle:
    writer = csv.DictWriter(handle, fieldnames=list(manifest[0].keys()))
    writer.writeheader()
    writer.writerows(manifest)

print("PROJECT WRITTEN:", PROJECT_IN)
print("LAYER COUNT:", len(project.mapLayers()))
print("LAYOUT COUNT:", len(project.layoutManager().layouts()))
print("MANIFEST:", manifest_path)


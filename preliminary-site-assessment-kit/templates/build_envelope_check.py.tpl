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

project = QgsProject.instance()
project.clear()
project.setCrs(QgsCoordinateReferenceSystem("EPSG:32631"))

context_path = os.path.join(root, "03_working", "CTX_buildings.gpkg")
context_layer = QgsVectorLayer(context_path, "CTX_buildings", "ogr")
if context_layer.isValid():
    context_layer.setRenderer(
        QgsSingleSymbolRenderer(
            QgsFillSymbol.createSimple(
                {
                    "color": "150,150,150,153",
                    "outline_color": "70,70,70,255",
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
                "color": "255,0,0,70",
                "outline_color": "0,0,0,255",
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
                "color": "30,90,220,120",
                "outline_color": "30,90,220,255",
                "outline_width": "0.4",
                "outline_width_unit": "MM",
                "outline_style": "dash",
                "style": "solid",
            }
        )
    )
)
project.addMapLayer(build_layer)

contours_path = os.path.join(root, "04_analysis", "contours_utm31.gpkg")
contours_layer = QgsVectorLayer(contours_path, "contours_utm31", "ogr")
assert contours_layer.isValid()
root_rule = QgsRuleBasedRenderer.Rule(None)
minor = QgsLineSymbol.createSimple(
    {"line_color": "130,130,130,255", "line_width": "0.15", "line_width_unit": "MM"}
)
major = QgsLineSymbol.createSimple(
    {"line_color": "70,70,70,255", "line_width": "0.4", "line_width_unit": "MM"}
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
    raster = QgsRasterLayer(raster_path, f"SHD_{azimuth}_{altitude}", "gdal")
    assert raster.isValid(), f"Could not load {raster_path}"
    raster.setOpacity(0.4)
    raster.setBlendMode(QPainter.CompositionMode_Multiply)
    project.addMapLayer(raster)
    if (azimuth, altitude) != (135, 30):
        project.layerTreeRoot().findLayer(raster.id()).setItemVisibilityChecked(False)

flow_path = os.path.join(root, "04_analysis", "flow_accumulation_log.tif")
flow_layer = QgsRasterLayer(flow_path, "flow_accumulation log", "gdal")
assert flow_layer.isValid()
shader = QgsRasterShader()
ramp = QgsColorRampShader()
ramp.setColorRampType(QgsColorRampShader.Interpolated)
ramp.setColorRampItemList(
    [
        QgsColorRampShader.ColorRampItem(0, QColor(255, 255, 255, 0)),
        QgsColorRampShader.ColorRampItem(64, QColor(180, 220, 255, 180)),
        QgsColorRampShader.ColorRampItem(160, QColor(60, 140, 220, 220)),
        QgsColorRampShader.ColorRampItem(255, QColor(10, 50, 140, 255)),
    ]
)
shader.setRasterShaderFunction(ramp)
flow_layer.setRenderer(QgsSingleBandPseudoColorRenderer(flow_layer.dataProvider(), 1, shader))
project.addMapLayer(flow_layer)
project.layerTreeRoot().findLayer(flow_layer.id()).setItemVisibilityChecked(False)

assert project.write(out), "Could not write project"
print("PROJECT WRITTEN:", out)
print("LAYER COUNT:", len(project.mapLayers()))

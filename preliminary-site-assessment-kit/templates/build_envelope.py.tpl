"""Build the envelope layer from the measured building footprint in the Rhino export.

The footprint is DXF layer `A$A - Site_context$A-SITE-BLDG$A-SITE-BLDG -E`:
786 drawing units x 1136 units = 7.86 m x 11.36 m. No standard setbacks are applied.
Written in UTM31N using the user-supplied north-west plot fence coordinate.
"""

import os
from osgeo import ogr, osr

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DXF = r"{{FOOTPRINT_DXF}}"
OUT = os.path.join(ROOT, "06_design", "envelope.gpkg")
ANCHOR_X, ANCHOR_Y = {{ANCHOR_E}}, {{ANCHOR_N}}
PLOT_X0, PLOT_Y0 = {{LOCAL_ORIGIN_X}}, {{LOCAL_ORIGIN_Y}}


def main():
    ds = ogr.Open(DXF)
    layer = ds.GetLayer()
    footprint = None
    for feature in layer:
        name = feature.GetField("Layer") or ""
        if "{{MANUAL_GEOMETRY}}" != "1" and "{{FOOTPRINT_LAYER}}" not in name:
            continue
        geom = feature.GetGeometryRef()
        if geom is None or geom.GetPointCount() < 4:
            continue
        ring = []
        for i in range(geom.GetPointCount()):
            x, y, _ = geom.GetPoint(i)
            ring.append(((x - PLOT_X0) / {{UNITS_PER_M}}, (y - PLOT_Y0) / {{UNITS_PER_M}}))
        footprint = ring
        break
    assert footprint, "Building footprint not found in DXF"

    if os.path.exists(OUT):
        os.remove(OUT)
    out = ogr.GetDriverByName("GPKG").CreateDataSource(OUT)
    srs = osr.SpatialReference()
    srs.ImportFromEPSG(32631)
    build_layer = out.CreateLayer("BUILDABLE", srs, ogr.wkbPolygon)
    build_layer.CreateField(ogr.FieldDefn("rule", ogr.OFTString))

    feature = ogr.Feature(build_layer.GetLayerDefn())
    feature.SetField("rule", "{{FOOTPRINT_RULE}}")
    ring = ogr.Geometry(ogr.wkbLinearRing)
    for x, y in footprint[:-1]:
        ring.AddPoint_2D(x + ANCHOR_X, y + ANCHOR_Y)
    ring.AddPoint_2D(footprint[0][0] + ANCHOR_X, footprint[0][1] + ANCHOR_Y)
    polygon = ogr.Geometry(ogr.wkbPolygon)
    polygon.AddGeometry(ring)
    feature.SetGeometry(polygon)
    build_layer.CreateFeature(feature)
    out = None

    print("FOOTPRINT LOCAL VERTICES:")
    for x, y in footprint[:-1]:
        print(" ", round(x, 4), round(y, 4))
    print("WROTE:", OUT)


if __name__ == "__main__":
    main()

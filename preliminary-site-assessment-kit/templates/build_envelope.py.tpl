"""Build the design geometry layers: proposed footprint, zones and existing buildings.

  BUILDABLE  proposed building footprint (optional; the layer is empty when
             no footprint is supplied and the site is read as open ground)
  ZONES      placement alternatives traced from a map (optional). Zones are
             alternatives, not parts of one scheme.
  EXISTING   rough existing building outlines traced from imagery (optional)

No standard setback is applied to any layer. Written in UTM31N using the
supplied anchor coordinate.
"""

import os
from osgeo import ogr, osr

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FOOTPRINT_DXF = r"{{FOOTPRINT_DXF}}"
ZONES_DXF = r"{{ZONES_DXF}}"
EXISTING_DXF = r"{{EXISTING_DXF}}"
OUT = os.path.join(ROOT, "06_design", "envelope.gpkg")
ANCHOR_X, ANCHOR_Y = {{ANCHOR_E}}, {{ANCHOR_N}}
PLOT_X0, PLOT_Y0 = {{LOCAL_ORIGIN_X}}, {{LOCAL_ORIGIN_Y}}
MANUAL = "{{MANUAL_GEOMETRY}}" == "1"
UNITS = {{UNITS_PER_M}}
FOOTPRINT_LAYER = "{{FOOTPRINT_LAYER}}"
ZONE_META = {{ZONE_META}}
EXISTING_META = {{EXISTING_META}}


def read_rings(path, layer_match):
    rings = []
    if not path or not os.path.exists(path):
        return rings
    ds = ogr.Open(path)
    if ds is None:
        return rings
    for feature in ds.GetLayer():
        name = feature.GetField("Layer") or ""
        if not MANUAL and layer_match not in name:
            continue
        geom = feature.GetGeometryRef()
        if geom is None or geom.GetPointCount() < 4:
            continue
        ring = []
        for i in range(geom.GetPointCount()):
            x, y, _ = geom.GetPoint(i)
            ring.append(((x - PLOT_X0) / UNITS, (y - PLOT_Y0) / UNITS))
        if abs(ring[0][0] - ring[-1][0]) < 1e-6 and abs(ring[0][1] - ring[-1][1]) < 1e-6:
            ring = ring[:-1]
        if len(ring) >= 3:
            rings.append(ring)
    return rings


def to_polygon(ring):
    geometry = ogr.Geometry(ogr.wkbPolygon)
    linear = ogr.Geometry(ogr.wkbLinearRing)
    for x, y in ring:
        linear.AddPoint_2D(x + ANCHOR_X, y + ANCHOR_Y)
    linear.AddPoint_2D(ring[0][0] + ANCHOR_X, ring[0][1] + ANCHOR_Y)
    geometry.AddGeometry(linear)
    return geometry


def main():
    srs = osr.SpatialReference()
    srs.ImportFromEPSG(32631)
    if os.path.exists(OUT):
        os.remove(OUT)
    out = ogr.GetDriverByName("GPKG").CreateDataSource(OUT)

    footprint = read_rings(FOOTPRINT_DXF, FOOTPRINT_LAYER)
    build_layer = out.CreateLayer("BUILDABLE", srs, ogr.wkbPolygon)
    build_layer.CreateField(ogr.FieldDefn("rule", ogr.OFTString))
    for ring in footprint[:1]:
        feature = ogr.Feature(build_layer.GetLayerDefn())
        feature.SetField("rule", "{{FOOTPRINT_RULE}}")
        feature.SetGeometry(to_polygon(ring))
        build_layer.CreateFeature(feature)

    zone_layer = out.CreateLayer("ZONES", srs, ogr.wkbPolygon)
    zone_layer.CreateField(ogr.FieldDefn("code", ogr.OFTString))
    zone_layer.CreateField(ogr.FieldDefn("name", ogr.OFTString))
    zone_layer.CreateField(ogr.FieldDefn("rule", ogr.OFTString))
    for index, ring in enumerate(read_rings(ZONES_DXF, "A-SITE-ZONE")):
        code, name = ZONE_META[index] if index < len(ZONE_META) else ("", "")
        feature = ogr.Feature(zone_layer.GetLayerDefn())
        feature.SetField("code", code)
        feature.SetField("name", name)
        feature.SetField("rule", "placement alternative traced from map imagery")
        feature.SetGeometry(to_polygon(ring))
        zone_layer.CreateFeature(feature)

    existing_layer = out.CreateLayer("EXISTING", srs, ogr.wkbPolygon)
    existing_layer.CreateField(ogr.FieldDefn("name", ogr.OFTString))
    existing_layer.CreateField(ogr.FieldDefn("rule", ogr.OFTString))
    for index, ring in enumerate(read_rings(EXISTING_DXF, "A-SITE-EXST")):
        name = EXISTING_META[index] if index < len(EXISTING_META) else f"BUILDING {index + 1}"
        feature = ogr.Feature(existing_layer.GetLayerDefn())
        feature.SetField("name", name)
        feature.SetField("rule", "rough outline traced from satellite imagery")
        feature.SetGeometry(to_polygon(ring))
        existing_layer.CreateFeature(feature)
    out = None

    print("BUILDABLE FOOTPRINT VERTICES:", len(footprint[0]) if footprint else 0)
    if footprint:
        for x, y in footprint[0]:
            print(" ", round(x, 4), round(y, 4))
    print("ZONES:", len(read_rings(ZONES_DXF, "A-SITE-ZONE")))
    print("EXISTING BUILDINGS:", len(read_rings(EXISTING_DXF, "A-SITE-EXST")))
    print("WROTE:", OUT)


if __name__ == "__main__":
    main()

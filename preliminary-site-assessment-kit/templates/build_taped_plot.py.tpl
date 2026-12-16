"""Build the authoritative taped plot polygon from the Rhino/DXF export.

Source: {{BOUNDARY_SOURCE_LABEL}}, layer {{BOUNDARY_LAYER}}.
Drawing units are 1/100 metre (940 drawing units = 9.40 m, verified against
the Rhino dimension annotations on layer G-ANNO-DIMS).

Outputs:
  05_survey/plot_taped.gpkg          local metres, NW corner at (0, 0)
  05_survey/plot_vertices.csv        vertex and segment audit table
  03_working/plot_utm31_provisional.gpkg  provisional UTM31N placement
"""

import csv
import os
from osgeo import ogr, osr

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DXF = r"{{BOUNDARY_DXF}}"
OUT_LOCAL = os.path.join(ROOT, "05_survey", "plot_taped.gpkg")
OUT_UTM = os.path.join(ROOT, "03_working", "plot_utm31_provisional.gpkg")
CSV_OUT = os.path.join(ROOT, "05_survey", "plot_vertices.csv")

ANCHOR_X, ANCHOR_Y = {{ANCHOR_E}}, {{ANCHOR_N}}  # measured NW plot fence corner


def near(a, b, tol=1e-6):
    return abs(a[0] - b[0]) < tol and abs(a[1] - b[1]) < tol


def main():
    ds = ogr.Open(DXF)
    lyr = ds.GetLayer()
    segments = []
    for feat in lyr:
        layer_name = feat.GetField("Layer") or ""
        if "{{MANUAL_GEOMETRY}}" != "1" and "{{BOUNDARY_LAYER}}" not in layer_name:
            continue
        geom = feat.GetGeometryRef()
        if geom is None or geom.GetPointCount() < 2:
            continue
        a = geom.GetPoint(0)
        b = geom.GetPoint(geom.GetPointCount() - 1)
        a2, b2 = (a[0], a[1]), (b[0], b[1])
        if near(a2, b2):
            continue
        segments.append((a2, b2))

    start = ({{LOCAL_ORIGIN_X}}, {{LOCAL_ORIGIN_Y}})
    chain = [start]
    current = start
    used = set()
    for _ in range(len(segments)):
        found = None
        for index, (a, b) in enumerate(segments):
            if index in used:
                continue
            if near(a, current):
                found = b
                used.add(index)
                break
            if near(b, current):
                found = a
                used.add(index)
                break
        if found is None:
            break
        if near(found, start):
            break
        chain.append(found)
        current = found
    closes = any(
        (near(a, chain[-1]) and near(b, start)) or (near(b, chain[-1]) and near(a, start))
        for a, b in segments
    )
    assert closes, "Boundary chain did not close"

    local = [((x - start[0]) / {{UNITS_PER_M}}, (y - start[1]) / {{UNITS_PER_M}}) for x, y in chain]
    if local[-1] == local[0]:
        local = local[:-1]

    for path in (OUT_LOCAL, OUT_UTM):
        if os.path.exists(path):
            os.remove(path)
        driver = ogr.GetDriverByName("GPKG")
        out = driver.CreateDataSource(path)
        srs = None
        if path == OUT_UTM:
            srs = osr.SpatialReference()
            srs.ImportFromEPSG(32631)
        layer = out.CreateLayer("PLOT_boundary", srs, ogr.wkbPolygon)
        layer.CreateField(ogr.FieldDefn("survey_status", ogr.OFTString))
        feature = ogr.Feature(layer.GetLayerDefn())
        feature.SetField("survey_status", "TAPED")
        ring = ogr.Geometry(ogr.wkbLinearRing)
        for x, y in local:
            if path == OUT_UTM:
                x, y = x + ANCHOR_X, y + ANCHOR_Y
            ring.AddPoint_2D(x, y)
        if path == OUT_UTM:
            ring.AddPoint_2D(local[0][0] + ANCHOR_X, local[0][1] + ANCHOR_Y)
        else:
            ring.AddPoint_2D(local[0][0], local[0][1])
        poly = ogr.Geometry(ogr.wkbPolygon)
        poly.AddGeometry(ring)
        feature.SetGeometry(poly)
        layer.CreateFeature(feature)
        out = None

    rows = []
    for i, (x, y) in enumerate(local):
        nx, ny = local[(i + 1) % len(local)]
        length = ((nx - x) ** 2 + (ny - y) ** 2) ** 0.5
        rows.append(
            {
                "id": i + 1,
                "x_m": f"{x:.4f}",
                "y_m": f"{y:.4f}",
                "UTM_E_m": f"{x + ANCHOR_X:.4f}",
                "UTM_N_m": f"{y + ANCHOR_Y:.4f}",
                "segment_to_next_m": f"{length:.4f}",
            }
        )
    with open(CSV_OUT, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    print("VERTEX COUNT:", len(local))
    for row in rows:
        print(row["id"], row["x_m"], row["y_m"], row["segment_to_next_m"])
    print("WROTE:", OUT_LOCAL, OUT_UTM, CSV_OUT, sep="\n  ")


if __name__ == "__main__":
    main()

"""Stage 10: numbered constraints/opportunities on the measured plot.

01_field/matrix.csv is the single source of truth for the wording. This script
holds only the plot-local coordinates of the ten points and writes them into
06_design/constraints.gpkg, so the GPKG attribute table and the design
response schedule stay identical.
"""

import csv
import os
from osgeo import ogr, osr

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_GPKG = os.path.join(ROOT, "06_design", "constraints.gpkg")
MATRIX_CSV = os.path.join(ROOT, "01_field", "matrix.csv")
ANCHOR_X, ANCHOR_Y = {{ANCHOR_E}}, {{ANCHOR_N}}

# Plot-local coordinates only, keyed by the id in matrix.csv.
POSITIONS = {{POSITIONS}}


def main():
    with open(MATRIX_CSV, newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 10, "Expected ten design response rows"

    if os.path.exists(OUT_GPKG):
        os.remove(OUT_GPKG)
    srs = osr.SpatialReference()
    srs.ImportFromEPSG(32631)
    ds = ogr.GetDriverByName("GPKG").CreateDataSource(OUT_GPKG)
    layer = ds.CreateLayer("constraints", srs, ogr.wkbPoint)
    for name, kind in [
        ("id", ogr.OFTInteger),
        ("kind", ogr.OFTString),
        ("finding", ogr.OFTString),
        ("evidence", ogr.OFTString),
        ("design_move", ogr.OFTString),
        ("sheet", ogr.OFTString),
    ]:
        layer.CreateField(ogr.FieldDefn(name, kind))

    for row in rows:
        point_id = int(row["id"])
        assert point_id in POSITIONS, f"No position for point {point_id}"
        feature = ogr.Feature(layer.GetLayerDefn())
        feature.SetField("id", point_id)
        feature.SetField("kind", row["kind"])
        feature.SetField("finding", row["finding"])
        feature.SetField("evidence", row["evidence"])
        feature.SetField("design_move", row["design_move"])
        feature.SetField("sheet", row["sheet"])
        x, y = POSITIONS[point_id]
        geom = ogr.Geometry(ogr.wkbPoint)
        geom.AddPoint_2D(x + ANCHOR_X, y + ANCHOR_Y)
        feature.SetGeometry(geom)
        layer.CreateFeature(feature)
    ds = None

    print("WROTE:", OUT_GPKG)
    print("SOURCE:", MATRIX_CSV)
    print("CONSTRAINTS:", sum(1 for row in rows if row["kind"] == "constraint"))
    print("OPPORTUNITIES:", sum(1 for row in rows if row["kind"] == "opportunity"))


if __name__ == "__main__":
    main()

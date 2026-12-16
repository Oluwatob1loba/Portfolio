"""Stage 7: filter the 5 GB Open Buildings CSV to a 250 m plot buffer.

Streams the gzip CSV, pre-filters by centroid latitude/longitude, then keeps
confidence >= 0.75 polygons that intersect a 250 m buffer of the measured plot.
Outputs CTX_buildings.gpkg in EPSG:32631 with a floors field for field survey.
"""

import csv
import gzip
import os
import sys
from osgeo import ogr, osr
from shapely import wkt

csv.field_size_limit(2**31 - 1)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = r"{{CONTEXT_CELL}}"
PLOT = os.path.join(ROOT, "03_working", "plot_utm31_provisional.gpkg")
ENVELOPE = os.path.join(ROOT, "06_design", "envelope.gpkg")
OUT = os.path.join(ROOT, "03_working", "CTX_buildings.gpkg")

BUFFER_M = {{CONTEXT_BUFFER_M}}
MIN_CONFIDENCE = {{MIN_CONFIDENCE}}
LAT_CENTRE, LON_CENTRE = {{LAT_CENTRE}}, {{LON_CENTRE}}  # derived from the measured anchor
DEG_MARGIN = {{DEG_MARGIN}}  # derived from the context buffer


def main():
    plot_ds = ogr.Open(PLOT)
    plot_layer = plot_ds.GetLayer()
    plot_feature = plot_layer.GetNextFeature()
    plot_geom = wkt.loads(plot_feature.GetGeometryRef().ExportToWkt())
    clip_area = plot_geom.buffer(BUFFER_M, quad_segs=16)

    envelope_ds = ogr.Open(ENVELOPE)
    envelope_layer = envelope_ds.GetLayerByName("BUILDABLE")
    footprint_feature = envelope_layer.GetNextFeature()
    footprint_geom = wkt.loads(footprint_feature.GetGeometryRef().ExportToWkt())

    source_srs = osr.SpatialReference()
    source_srs.ImportFromEPSG(4326)
    target_srs = osr.SpatialReference()
    target_srs.ImportFromEPSG(32631)
    source_srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    target_srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    transform = osr.CoordinateTransformation(source_srs, target_srs)

    if os.path.exists(OUT):
        os.remove(OUT)
    out = ogr.GetDriverByName("GPKG").CreateDataSource(OUT)
    layer = out.CreateLayer("CTX_buildings", target_srs, ogr.wkbPolygon)
    for name, kind in [
        ("confidence", ogr.OFTReal),
        ("area_in_meters", ogr.OFTReal),
        ("latitude", ogr.OFTReal),
        ("longitude", ogr.OFTReal),
        ("full_plus_code", ogr.OFTString),
        ("floors", ogr.OFTInteger),
    ]:
        layer.CreateField(ogr.FieldDefn(name, kind))

    total = prefiltered = kept = excluded = 0
    with gzip.open(SOURCE, "rt", encoding="utf-8", errors="replace", newline="") as handle:
        reader = csv.reader(handle)
        header = next(reader)
        print("HEADER:", header, flush=True)
        for row in reader:
            total += 1
            if len(row) < 5:
                continue
            try:
                lat = float(row[0])
                lon = float(row[1])
                conf = float(row[3])
            except ValueError:
                continue
            if conf < MIN_CONFIDENCE:
                continue
            if abs(lat - LAT_CENTRE) > DEG_MARGIN or abs(lon - LON_CENTRE) > DEG_MARGIN:
                continue
            prefiltered += 1
            geometry = ogr.CreateGeometryFromWkt(row[4])
            if geometry is None:
                continue
            geometry.AssignSpatialReference(source_srs)
            geometry.Transform(transform)
            candidate = wkt.loads(geometry.ExportToWkt())
            if not candidate.is_valid:
                candidate = candidate.buffer(0)
            if candidate.is_empty or not candidate.intersects(clip_area):
                continue
            # Open Buildings polygons are coarse and can merge the subject plot
            # with its own building. The measured footprint is authoritative,
            # so a candidate that materially overlaps the plot or the footprint
            # is not context. Same rule as geo_runner._clean_context.
            if candidate.intersects(footprint_geom):
                if (
                    candidate.intersection(plot_geom).area > 2.0
                    or candidate.intersection(footprint_geom).area > 2.0
                ):
                    excluded += 1
                    continue
            clipped = candidate.intersection(clip_area)
            feature = ogr.Feature(layer.GetLayerDefn())
            feature.SetField("confidence", conf)
            try:
                feature.SetField("area_in_meters", float(row[2]))
            except ValueError:
                pass
            feature.SetField("latitude", lat)
            feature.SetField("longitude", lon)
            feature.SetField("full_plus_code", row[5] if len(row) > 5 else "")
            out_geom = ogr.CreateGeometryFromWkt(clipped.wkt)
            feature.SetGeometry(out_geom)
            layer.CreateFeature(feature)
            kept += 1
            if kept % 100 == 0:
                print("PROGRESS", total, prefiltered, kept, flush=True)
    out = None
    print("TOTAL ROWS:", total, flush=True)
    print("PREFILTERED:", prefiltered, flush=True)
    print("EXCLUDED SUBJECT BLOB:", excluded, flush=True)
    print("KEPT:", kept, flush=True)
    print("WROTE:", OUT, flush=True)


if __name__ == "__main__":
    main()

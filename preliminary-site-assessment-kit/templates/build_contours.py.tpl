"""Stage 6: contours from a supplied 3D DXF or from a supplied DEM.

Two evidence modes are supported:
  dxf  - clip existing 3D contour polylines to the plotted buffer
  dem  - extract contours from the warped DEM over a configurable box around
         the site, then clip the result to the plotted buffer
  none - write an empty, valid layer so the sheets can state
         "GROUND LEVELS NOT SUPPLIED" without inventing elevations
"""

import math
import os

import numpy as np
from osgeo import gdal, ogr, osr
from shapely import wkt
from shapely.geometry import LineString

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE_DXF = r"{{CONTOUR_DXF}}"
DEM_TIF = r"{{WARPED_DEM}}"
MODE = "{{CONTOUR_SOURCE}}"
PLOT = os.path.join(ROOT, "03_working", "plot_utm31_provisional.gpkg")
OUT = os.path.join(ROOT, "04_analysis", "contours_utm31.gpkg")
TEMP = os.path.join(ROOT, "04_analysis", "contours_dem_temp.gpkg")
BUFFER_M = {{CONTOUR_BUFFER_M}}
EXTRACTION_RADIUS_M = {{CONTOUR_EXTRACTION_RADIUS_M}}
INTERVAL_M = {{CONTOUR_INTERVAL_M}}


def line_parts(geom):
    if geom is None or geom.is_empty:
        return []
    if geom.geom_type == "LineString":
        return [geom]
    if geom.geom_type == "MultiLineString":
        return list(geom.geoms)
    if geom.geom_type == "GeometryCollection":
        parts = []
        for item in geom.geoms:
            parts.extend(line_parts(item))
        return parts
    return []


def empty_output(srs):
    if os.path.exists(OUT):
        os.remove(OUT)
    out = ogr.GetDriverByName("GPKG").CreateDataSource(OUT)
    layer = out.CreateLayer("contours", srs, ogr.wkbLineString25D)
    layer.CreateField(ogr.FieldDefn("elev", ogr.OFTReal))
    return out, layer


def add_segment(layer, part, elevation):
    if part.length < 0.01:
        return 0
    geom = ogr.Geometry(ogr.wkbLineString25D)
    for x, y in list(part.coords):
        geom.AddPoint(float(x), float(y), float(elevation))
    feature = ogr.Feature(layer.GetLayerDefn())
    feature.SetField("elev", float(elevation))
    feature.SetGeometry(geom)
    layer.CreateFeature(feature)
    return 1


def from_dxf(out, layer, clip_area, srs):
    if not SOURCE_DXF or not os.path.exists(SOURCE_DXF):
        return 0
    source_ds = ogr.Open(SOURCE_DXF)
    if source_ds is None:
        return 0
    kept = 0
    for feature in source_ds.GetLayer():
        geom = feature.GetGeometryRef()
        if geom is None or geom.GetPointCount() < 2:
            continue
        points = [geom.GetPoint(i) for i in range(geom.GetPointCount())]
        elevation = round(points[0][2], 3)
        if elevation <= 0:
            continue
        line = LineString([(p[0], p[1]) for p in points])
        if not line.intersects(clip_area):
            continue
        for part in line_parts(line.intersection(clip_area)):
            kept += add_segment(layer, part, elevation)
    return kept


def dem_subset(raster, bounds):
    transform = raster.GetGeoTransform()
    inverse = gdal.InvGeoTransform(transform)
    minx, miny, maxx, maxy = bounds
    px0, py0 = gdal.ApplyGeoTransform(inverse, minx, maxy)
    px1, py1 = gdal.ApplyGeoTransform(inverse, maxx, miny)
    xoff = max(0, int(math.floor(px0)))
    yoff = max(0, int(math.floor(py0)))
    x1 = min(raster.RasterXSize, int(math.ceil(px1)) + 1)
    y1 = min(raster.RasterYSize, int(math.ceil(py1)) + 1)
    if x1 <= xoff or y1 <= yoff:
        return None
    return gdal.Translate(
        "", raster, format="MEM", srcWin=[xoff, yoff, x1 - xoff, y1 - yoff]
    )


def from_dem(out, layer, clip_area, srs):
    if not DEM_TIF or not os.path.exists(DEM_TIF):
        return 0
    raster = gdal.Open(DEM_TIF)
    if raster is None:
        return 0
    minx, miny, maxx, maxy = plot_bounds
    box = (
        minx - EXTRACTION_RADIUS_M,
        miny - EXTRACTION_RADIUS_M,
        maxx + EXTRACTION_RADIUS_M,
        maxy + EXTRACTION_RADIUS_M,
    )
    subset = dem_subset(raster, box)
    if subset is None:
        return 0
    band = subset.GetRasterBand(1)
    values = band.ReadAsArray().astype(float)
    nodata = band.GetNoDataValue()
    if nodata is not None:
        values = np.where(values == nodata, np.nan, values)
    finite = values[np.isfinite(values)]
    if finite.size == 0:
        return 0

    if os.path.exists(TEMP):
        os.remove(TEMP)
    # GDAL infers the output driver from the .gpkg extension here. Passing
    # format="GPKG" emits -of, which this GDALContourOptions parser rejects.
    options = gdal.ContourOptions(
        layerName="levels",
        elevationName="elev",
        interval=INTERVAL_M,
        with3d=True,
    )
    result = gdal.Contour(TEMP, subset, options=options)
    result = None
    subset = None
    raster = None

    temp_ds = ogr.Open(TEMP)
    if temp_ds is None:
        return 0
    kept = 0
    for feature in temp_ds.GetLayer():
        geom = feature.GetGeometryRef()
        if geom is None or geom.GetPointCount() < 2:
            continue
        elevation = feature["elev"]
        if elevation is None:
            elevation = geom.GetPoint(0)[2]
        elevation = round(float(elevation), 3)
        if elevation <= 0:
            continue
        points = [geom.GetPoint(i) for i in range(geom.GetPointCount())]
        line = LineString([(p[0], p[1]) for p in points])
        if not line.intersects(clip_area):
            continue
        for part in line_parts(line.intersection(clip_area)):
            kept += add_segment(layer, part, elevation)
    temp_ds = None
    return kept


def main():
    global plot_bounds
    plot_ds = ogr.Open(PLOT)
    plot_layer = plot_ds.GetLayer()
    plot_feature = plot_layer.GetNextFeature()
    plot_geom = wkt.loads(plot_feature.GetGeometryRef().ExportToWkt())
    plot_bounds = plot_geom.bounds
    clip_area = plot_geom.buffer(BUFFER_M, quad_segs=16)

    srs = osr.SpatialReference()
    srs.ImportFromEPSG(32631)
    out, layer = empty_output(srs)
    kept = 0
    if MODE == "dxf":
        kept = from_dxf(out, layer, clip_area, srs)
    elif MODE == "dem":
        kept = from_dem(out, layer, clip_area, srs)
    out = None
    print("CONTOUR SOURCE:", MODE)
    print("CLIPPED SEGMENTS:", kept)
    print("WROTE:", OUT)


if __name__ == "__main__":
    main()

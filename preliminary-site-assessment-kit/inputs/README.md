# Input data folder

Put the source files for a measured run in this folder, renamed as listed
below. The repository does not commit any of them: the Open Buildings cell
alone is about 2 GB, and boundary or terrain files may come from a client
project.

## Files the kit expects

| File | Required? | What it is |
| --- | --- | --- |
| `boundary.dxf` | Yes for a measured run | Measured boundary and building footprint layers (`A-SITE-BNDY`, `A-SITE-BLDG`) in local drawing units. DXF is a CAD exchange format that QGIS and Rhino can both read |
| `context_cell.csv.gz` | Optional | A Google Open Buildings v3 S2 cell covering the site and surroundings. Open Buildings is a dataset of building footprints; an S2 cell is one tile in the grid the data is published in. This file is large and is not committed |
| `contours_3d.dxf` | Optional | 3D contour polylines with Z elevations, in the project CRS (coordinate reference system, the map projection the coordinates are expressed in) |
| `dem.tif` | Optional | A DEM (digital elevation model, a raster grid where each cell holds a ground height), used for contour extraction, hillshades and flow accumulation |

The low-input tier uses none of these. Its boundary and footprint are typed
directly into `site.low_input.yml` as local metre coordinates.

## Wind

Wind is fetched from Open-Meteo automatically when `analysis.wind_json` is
`null`. If you already have a local wind archive in JSON format (a plain-text
data format), set `wind_json` to its path instead. Set `wind_timezone` to the
site's IANA timezone name (the standard list of timezone names, such as
`Africa/Lagos`) so the hourly timestamps line up with local time.

## Ground-level inputs

The `analysis.contour_source` setting decides where ground levels come from:

| Inputs present | `contour_source` | What happens |
| --- | --- | --- |
| Both `contours_3d.dxf` and `dem.tif` | `auto` | The DXF contours are used for the contour drawings, and the DEM supplies terrain rasters |
| Only `contours_3d.dxf` | `auto` or `dxf` | The DXF supplies contours; the terrain sheets are omitted |
| Only `dem.tif` | `auto` or `dem` | The engine extracts contours from the DEM across `analysis.contour_extraction_radius_m` around the georeferenced plot (default 1000 m), then clips them to `analysis.contour_buffer_m` for the sheets |
| Neither input | `auto` or `none` | The sheets state **GROUND LEVELS NOT SUPPLIED**. No elevation is guessed |

Setting `contour_source: none` explicitly keeps the no-levels mode even if a
file happens to be present.

## Where the data comes from

`site.example.yml` shows the input structure with placeholders. Substitute your
own measured values in `site.yml`; the example values are not a survey.

Building footprints in the public example come from Google Open Buildings v3,
wind from Open-Meteo, and terrain from OpenTopography or a supplied DEM. Those
sources keep their own attribution terms, so check them before publishing
derived outputs.

## Before you run

- Place the files here with the names above, or point the configuration at
  other paths.
- Check that `drawing_units_per_metre` matches the DXF units (for example 100
  when the DXF is in centimetres and the site is modelled in metres).
- Check `project.epsg` and the anchor coordinates, since the kit needs one
  measured point to place the drawing and fetch wind.
- For a public copy, set the display overrides in `project` as described in
  `../docs/NAMING_AND_DISCLOSURE.md`.

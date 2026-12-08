# Input data folder

Put the source files for `site.example.yml` here, renamed as follows:

| File | What it is |
|---|---|
| `boundary.dxf` | Measured boundary and building-footprint layers (`A-SITE-BNDY`, `A-SITE-BLDG`) in local drawing units |
| `context_cell.csv.gz` | Google Open Buildings v3 S2 cell covering the site. This is large (about 2 GB) and is **not** committed |
| `contours_3d.dxf` | Optional 3D contour polylines with Z elevations, in the project CRS |
| `dem.tif` | Optional DEM used for contour extraction, hillshades and flow accumulation |

Wind is fetched from Open-Meteo automatically when `analysis.wind_json` is `null`. If you already have a local wind archive in JSON format, set `wind_json` to its path instead.

## Ground-level inputs

- With both `contours_3d.dxf` and `dem.tif`, `contour_source: auto` uses the DXF contours and the DEM for terrain rasters.
- With only `contours_3d.dxf`, the DXF supplies contours and the terrain sheets are omitted.
- With only `dem.tif`, the engine extracts contours from the DEM. The extraction box is controlled by `analysis.contour_extraction_radius_m`; the default is `1000` m around the georeferenced plot. The contours are then clipped to `analysis.contour_buffer_m` for the sheets.
- With neither input, or with `contour_source: none`, the sheets state **GROUND LEVELS NOT SUPPLIED**. No elevation is guessed.

None of these source files are included in the repository. `site.example.yml` shows the input structure with placeholders; substitute your own measured values in `site.yml`.

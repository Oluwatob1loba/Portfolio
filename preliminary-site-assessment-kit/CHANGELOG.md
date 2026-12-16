# Changelog

## 0.4.0

- Added a geospatial diagnostics core (`geo_core.py`) with synthetic validation tests: NOAA solar geometry, priority-flood sink fill, D8 flow, Horn slope/aspect, curvature, TPI, TWI, 1 m horizon ray-marching, sky view factor, hourly solar exposure, facade exposure, shadow projection, radial viewshed, urban morphology, frontal area index, wind climatology and Weibull fits.
- Added `geo_runner.py` to run the diagnostics from `site.yml`, write rasters to `04_analysis/geo/` and numbers to `01_field/geo_metrics.json`.
- Added `geo_atlas.py` to render a seven-page A3 Geospatial Diagnostics Atlas (site evidence, terrain/hydrology, solar, viewshed/SVF, morphology/wind, uncertainty, findings/methods).
- Added Monte Carlo uncertainty for vertex and DEM error and a building-height scenario sweep.
- Fixed rule findings leaking raw `{metric}` braces onto the constraint and opportunity panels.
- Added `example_geospatial_atlas.pdf` to the public release.
- Restyled the twelve sheets to the atlas language: shared paper, ink, muted, rule and accent values, letter-spaced capital headings, white map panels and cards on warm paper, ink header rule, thin footer rule and card-style title block.
- Added four key-figure cards per sheet drawn from the diagnostics, with GAP cards and a reason where a block is unavailable. Diagnostics now run before the sheets so both quote the same numbers.
- Retuned map symbols and the wind rose to the atlas palette; context footprints are now drawn in sand, the plot in the accent red and the measured footprint in ink.
- Context filtering now drops the Open Buildings blob that overlaps the subject plot or footprint, matching the diagnostics rule (479 to 478 footprints in the worked example).
- Removed every em dash and en dash from the engine, templates, public release and project notes.

## 0.3.0

- Added a low-input evidence tier: boundary and footprint vertices typed from a map trace or tape, with no DXF and no Open Buildings cell required.
- Added an `observations` section for plain-language field notes, printed as observed evidence only.
- Made context, contours, DEM and terrain genuinely optional while keeping their gaps explicit.
- Fixed timezone strings being treated as file paths, GDAL DXF header discovery, and empty-context statistics.
- Added `site.low_input.yml` as a worked no-special-tooling example.

## 0.2.0

- Added an in-QGIS engine runner scaffold. The portable engine runs in the current interpreter and streams its log into the panel; the GUI click-through in a real QGIS profile is not yet verified.
- Added a local `QgsProject()` to the generated QGIS build so a plugin run does not clear the user's active project.
- Added engine-location discovery through `PSA_ENGINE_ROOT` for installs outside the portable kit folder.
- Added unit tests for log streaming and engine-location discovery.
- Filled Plugin Manager metadata with the `Oluwatob1loba` GitHub identity and maintainer email.

## 0.1.0

- Added a QGIS plugin scaffold with a guided input panel, validation and `site.yml` writer.
- Added display-only overrides for public copies: anchor, wind grid, site line, boundary source and contour source.
- Regenerated the public example with neutral labels and withheld location/coordinate displays.
- Added MIT licence, contribution guide, limitations, roadmap, architecture, naming and thread documents.
- Kept the regulatory rulebook empty by design.

## 0.0.1

- Baseline portable assessment kit: one YAML input surface, contour modes, heuristic library and 12 A2 preliminary sheets.

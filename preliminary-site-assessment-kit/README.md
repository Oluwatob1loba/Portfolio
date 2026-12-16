# Preliminary Site Assessment Kit

A client-facing starter kit for turning a small set of site inputs into a board-ready preliminary assessment. It is designed to be adapted with an AI assistant on the user's own laptop: the user supplies inputs and makes decisions, the assistant edits the YAML and runs the kit, and the outputs keep every gap visible.

The method is site-independent and has two evidence tiers:

- **Measured tier**: a surveyed DXF boundary and footprint, optional Open Buildings context, optional contours and DEM.
- **Low-input tier**: a boundary traced from a web map or measured with a tape, a footprint measured by hand, plain-language observations, and no special data files. Output is labelled unverified.

This is not a survey, not a statutory approval and not a finished design proposal. It produces a defensible first conversation set.

## What is in this folder

- `engine.py`, `run.py`, `run.bat`: the portable batch pipeline.
- `templates/`: tokenised QGIS and PDF build scripts.
- `rules/general.yml`: evaluated design moves.
- `rules/heuristics_library.yml`: a growing catalogue of architectural rules of thumb.
- `rules/local_regulatory.yml`: an empty slot for a reviewed local corpus. No statutory rule is guessed.
- `site.low_input.yml`: worked low-input config: no DXF, no Open Buildings cell, no terrain file.
- `qgis_plugin/site_assessment/`: a QGIS plugin scaffold with a guided input panel and config writer.
- `example_output.pdf` and `example_contact_sheet.png`: a sanitised 12-sheet worked example.
- `example_geospatial_atlas.pdf`: a sanitised seven-page diagnostics atlas (terrain, solar, viewshed, morphology, wind, uncertainty, findings).
- `geo_core.py`, `geo_runner.py`, `geo_atlas.py`: the analytical core, runner and atlas renderer.
- `tests/test_geo_core.py`: 19 synthetic validation tests for the analytical routines.
- `docs/`: architecture, limitations, naming rules and thread roadmap.

Source data is not included. See `inputs/README.md` for the file names the kit expects.

## Quick start

1. Copy this folder into your project area.
2. Choose a tier:
   - **Low input:** copy `site.low_input.yml` to `site.yml`. Type boundary and footprint vertices from a web map or tape. Leave the cell, contour and DEM paths null. Add observations in plain English.
   - **Measured:** put your DXF, Open Buildings cell and optional terrain inputs in `inputs/`. Copy `site.template.yml` to `site.yml`.
3. Let an AI assistant fill the config with you, or edit it by hand.
4. Run `run.bat`.
5. Open the generated PDFs and QGIS project from `outputs.root`.

The low-input tier still needs an approximate map point for drawing placement and free wind data. It is labelled as approximate on every sheet. Nothing is invented when a value is missing.

The QGIS plugin is an alternative to hand-editing `site.yml`. It collects inputs, checks them and writes the config; the kit is then run with `run.bat`. The in-session run path is still a scaffold and has not been verified in a real QGIS profile.

## Geospatial diagnostics

Every run also produces `01_field/geo_metrics.json`, rasters in `04_analysis/geo/`, and a seven-page A3 diagnostics atlas:

1. site evidence and provenance;
2. terrain and hydrology (priority-flood fill, D8 flow, slope/aspect, TWI, profiles);
3. solar geometry (NOAA sun path, horizon ray-marching, hourly solar exposure, SVF, shadows, facade exposure, height scenarios);
4. viewshed and sky exposure (radial visibility sweeps from boundary observers, SVF map, horizon openness);
5. urban morphology and wind (orientation, spacing, coverage, frontal area index, wind rose, Weibull, seasonal shift);
6. uncertainty and sensitivity (Monte Carlo vertex/DEM error, scenario band, assumptions register);
7. quantified findings with evidence grades and methods.

Where a DEM or context layer is missing, the relevant page is an explicit gap. Building heights are a labelled scenario; the sweep shows sensitivity. Clear-sky solar geometry is not an irradiance simulation. Run the validation tests with `python -m unittest tests.test_geo_core` under OSGeo4W Python.

The twelve sheets and the atlas share one visual language: the same warm paper, ink and accent palette, letter-spaced capital headings, white panels on paper and the same rule system. Each sheet carries four key-figure cards drawn from the diagnostics (plot area, slope, solar access, sky view factor, wind, and so on). Where a diagnostic block is unavailable the card states GAP and the reason, so the sheets and the atlas never disagree.

## Design suggestions

The kit does not select from a fixed list of thirteen rules. It draws from a **growing general design heuristics library**:

- `rules/general.yml` holds 41 active, evaluated rules.
- `rules/heuristics_library.yml` holds a 56-entry catalogue across ten categories.
- Entries are marked as `active`, `needs_metric` or `research_candidate`, so the library can grow as new metrics and sources are added.
- Numeric triggers are screening thresholds, not legal standards.

Contributions to the library are welcome. See `CONTRIBUTING.md`.

## Public naming

The worked example uses neutral labels, withheld location text and display overrides for coordinates and wind-grid references. The original case-study name stays in the private analysis documents only. See `docs/NAMING_AND_DISCLOSURE.md`.

## Licence

MIT. See `LICENSE`. The checked `Portfolio` repository has no root licence file, so this folder keeps its own MIT `LICENSE`. If that changes, follow the repository root licence and do not add a second root licence without agreement.

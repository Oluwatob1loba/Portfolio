# Preliminary Site Assessment Kit

A client-facing starter kit that turns a small set of site inputs into a
preliminary assessment you can take into a first design conversation. The
intended output is a set of presentation sheets and a diagnostics atlas that
show what is known about a plot, how it was worked out and where the gaps are.

The kit is designed to be adapted on your own laptop, with or without an AI
assistant. You supply the inputs and make the design decisions; if you use an
assistant, it edits the configuration file and runs the kit for you. Either way
every gap in the evidence stays visible on the drawings.

It is not a land survey, not a statutory planning approval and not a finished
design proposal. It produces a defensible first conversation set: enough to
ask better questions and to see which assumptions are carrying weight.

## Two evidence tiers

| Tier | What you need | How the output is labelled |
| --- | --- | --- |
| **Measured** | A surveyed boundary and footprint in a DXF file (a CAD exchange format), optional Open Buildings context, optional contour lines and a DEM (digital elevation model, a grid of ground heights) | Measured inputs and derived layers are labelled separately |
| **Low-input** | A boundary traced from a web map or measured with a tape, a footprint measured by hand, plain-language observations, and no special data files | Output is labelled unverified and approximate |

Both tiers go through the same engine and produce the same twelve sheets and
seven-page atlas. The low-input tier still needs an approximate map point to
place the drawing and fetch free wind data; that point is labelled as
approximate on every sheet. Nothing is invented when a value is missing.

## What one run produces

From one configuration file, the kit produces two complementary sets that share
one visual language:

**Twelve A2 preliminary sheets (PDF, vector with selectable text):**

1. Site location and context
2. Site density and figure-ground
3. Neighbouring development
4. Ground levels and contours
5. Indicative solar exposure
6. Indicative drainage pathways
7. Wind climate
8. Measured building envelope
9. Site constraints
10. Design opportunities
11. Basis of assessment and limitations
12. Design response schedule

**A seven-page A3 geospatial diagnostics atlas:**

1. Site evidence and overview
2. Terrain and hydrology
3. Solar geometry and shadow potential
4. Viewshed and sky exposure
5. Urban morphology and wind climatology
6. Uncertainty and sensitivity
7. Findings, methods and provenance

The run also writes machine-readable results to `01_field/` (metrics as JSON
and CSV, plain-text data formats), rasters to `04_analysis/geo/` (grid images
where each pixel holds a value), a QGIS project (QGIS is the open-source
desktop GIS used to build the drawings) and a working folder under
`outputs.root`. Diagnostics run before the sheets, so the key-figure cards on
the sheets and the atlas pages quote the same numbers. Where a diagnostic block
is unavailable, its card states GAP and gives the reason.

## How it works

The whole run is driven by `site.yml`, a YAML file (a plain-text settings file
written as indented key and value lines). `engine.py` loads that file, collects
measured metrics and evaluates the design rules. The scripts in `templates/`
build the QGIS project, the sheets and the atlas. `run.py` puts the steps in
order, and `run.bat` launches it on Windows with the OSGeo4W environment (the
Windows distribution that bundles QGIS, GDAL and the Python libraries the kit
needs).

Every intermediate product is written under the output root set in the
configuration. The source workspace is never modified, and source data is not
committed to the repository.

## Folder map

| Path | What it is |
| --- | --- |
| `engine.py`, `run.py`, `run.bat` | The portable batch pipeline |
| `site.example.yml` | Worked measured configuration with placeholders and comments |
| `site.low_input.yml` | Worked low-input configuration: no DXF, no Open Buildings cell, no terrain file |
| `site.template.yml` | Blank starting template |
| `templates/` | Tokenised QGIS and PDF build scripts |
| `rules/general.yml` | 41 active, evaluated design rules |
| `rules/heuristics_library.yml` | 56-entry catalogue of architectural rules of thumb across ten categories |
| `rules/local_regulatory.yml` | An empty slot for a reviewed local corpus; no statutory rule is guessed |
| `geo_core.py` | Analytical routines for terrain, solar, viewshed, morphology, wind and uncertainty |
| `geo_runner.py` | Runs the diagnostics from `site.yml` and writes rasters and metrics |
| `geo_atlas.py` | Renders the seven-page diagnostics atlas |
| `tests/test_geo_core.py` | 19 synthetic validation tests for the analytical routines |
| `example_output.pdf`, `example_contact_sheet.png` | Sanitised twelve-sheet worked example |
| `example_geospatial_atlas.pdf` | Sanitised seven-page diagnostics atlas |
| `inputs/` | Placeholder folder for source files; see `inputs/README.md` |
| `qgis_plugin/` | QGIS plugin scaffold and its tests |
| `docs/` | Architecture, naming and disclosure, and research threads |
| `LIMITATIONS.md`, `ROADMAP.md`, `CONTRIBUTING.md`, `CHANGELOG.md` | Limits, phases, contribution guide and version history |

## Quick start

1. Copy this folder into your project area.
2. Choose a tier:
   - **Low input:** copy `site.low_input.yml` to `site.yml`. Type the boundary
     and footprint vertices from a web map or tape, leave the cell, contour and
     DEM paths null, and add plain-language observations.
   - **Measured:** put your DXF, Open Buildings cell and optional terrain files
     in `inputs/`, then copy `site.template.yml` to `site.yml`.
3. Fill the configuration by hand or with an AI assistant.
4. Run `run.bat`.
5. Open the generated PDFs and QGIS project under `outputs.root`.

The QGIS plugin is an alternative to hand-editing `site.yml`. It collects
inputs in a guided panel, checks them and writes the configuration; you then
run the kit with `run.bat`. The in-session run path is still a scaffold and has
not been verified in a real QGIS profile. See
`qgis_plugin/site_assessment/README.md`.

## Geospatial diagnostics

Every run also produces `01_field/geo_metrics.json`, rasters in
`04_analysis/geo/` and the seven-page atlas. The pages are built to be read
together, each one stating what went in and what was derived.

1. **Site evidence and provenance.** What was supplied, what was derived, and
   which inputs were missing, with the origin of each input recorded.
2. **Terrain and hydrology.** Priority-flood fill (a method that fills dips in
   the elevation grid so water can drain across it), D8 flow (each cell drains
   to its steepest downhill neighbour), slope and aspect, TWI (topographic
   wetness index, a measure of how much upslope area drains into a cell) and
   terrain profiles.
3. **Solar geometry.** The NOAA sun-position algorithm (a standard formula for
   the sun's angle at a given place and time), horizon ray-marching (stepping
   outward along a ray until it meets terrain or a building), hourly solar
   exposure, sky view factor (the share of sky visible from a point), shadow
   projection, facade exposure and a building-height scenario sweep. This is
   clear-sky direct beam geometry, not an irradiance simulation.
4. **Viewshed and sky exposure.** Radial visibility sweeps from observers along
   the site boundary, an SVF map and horizon openness.
5. **Urban morphology and wind.** Orientation, spacing, coverage, frontal area
   index (how much building face the wind meets per unit of ground area), wind
   rose, Weibull distribution (a curve commonly used to describe how often each
   wind speed occurs) and seasonal shift.
6. **Uncertainty and sensitivity.** Monte Carlo runs (repeating a calculation
   with randomly varied inputs to see how far the result moves) for boundary
   vertex and DEM error, a scenario band and an assumptions register.
7. **Quantified findings.** Findings with evidence grades and the method behind
   each one.

Where a DEM or context layer is missing, the relevant page is an explicit gap.
Building heights are a labelled scenario, and the sweep shows how sensitive the
findings are to that assumption.

## Design suggestions

The kit does not work from a fixed list of thirteen rules. It draws from a
growing library of general design heuristics (rules of thumb that prompt a
discussion rather than decide the design):

- `rules/general.yml` holds 41 active rules that are evaluated on every run.
- `rules/heuristics_library.yml` holds a 56-entry catalogue across ten
  categories.
- Entries carry a status: `active`, `needs_metric` (the idea is recorded but
  the kit does not yet compute the number it needs) or `research_candidate`.
- Numeric triggers are screening thresholds, not legal standards.
- `rules/local_regulatory.yml` is deliberately empty until a reviewed local
  corpus with named instruments exists. No statutory number is guessed.

A rule is a prompt for discussion, not a substitute for design judgement.
Contributions to the library are welcome; see `CONTRIBUTING.md`.

## Visual language and readability

The twelve sheets and the atlas share one visual system: the same warm paper,
ink and accent palette, letter-spaced capital headings, white map panels on
paper, and the same rule and footer system. Each sheet carries four key-figure
cards drawn from the diagnostics, covering plot area, slope, solar access, sky
view factor, wind and so on. Where a block is unavailable the card says GAP
with the reason, so the sheets and the atlas never disagree.

Both PDFs keep their text selectable. The raster previews on the website are
convenient thumbnails, not a higher-resolution source; the PDF is the document
to read or print.

## Running the tests

The analytical routines need the OSGeo4W Python that ships with QGIS, because
they import numpy, scipy and the geospatial libraries. From this folder:

```bat
C:\OSGeo4W\bin\python-qgis.bat -m unittest tests.test_geo_core
```

For the plugin tests:

```bat
cd qgis_plugin
C:\OSGeo4W\bin\python-qgis.bat -m unittest discover -s tests -v
```

The geo tests cover the numerical routines on synthetic inputs; the plugin
tests cover config writing, engine discovery and log streaming. They do not
replace a full run on real data.

## Public naming

The worked example uses neutral labels, withheld location text and display
overrides for coordinates and wind-grid references. The original case-study
name stays in the private analysis documents only. See
`docs/NAMING_AND_DISCLOSURE.md`.

## Licence

MIT. See `LICENSE`. The checked `Portfolio` repository has no root licence
file, so this folder keeps its own MIT licence. If a root licence is added
later, follow it and do not add a second root licence without agreement.

## Where to read next

- `LIMITATIONS.md`: what the kit is not and what each output can support.
- `ROADMAP.md`: what is done and what is planned.
- `docs/PLUGIN_ARCHITECTURE.md`: how the QGIS plugin wraps the portable engine.
- `docs/NAMING_AND_DISCLOSURE.md`: public labels and privacy rules.
- `inputs/README.md`: the files the kit expects.

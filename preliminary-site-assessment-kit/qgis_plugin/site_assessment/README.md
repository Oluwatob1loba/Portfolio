# Preliminary Site Assessment plugin

A small QGIS plugin scaffold for people who would rather fill a form than
hand-edit a YAML file (a plain-text settings file laid out in indented key and
value lines) before running the site assessment kit. It collects the measured
inputs inside QGIS, checks them, and writes the `site.yml` file that the
portable kit uses.

QGIS is the open-source desktop GIS (geographic information system) used to
build the assessment drawings. The plugin is a guided front end, not a
replacement for the engine: the kit still does the analysis and the drawing.

## What it does now (Phase 1 scaffold)

- Opens a guided panel from the QGIS Vector menu.
- Asks for measured inputs in plain English.
- Checks that required files exist and that numbers are numbers.
- Writes a `site.yml` for the portable assessment kit.
- Lets the user hide coordinates and wind-grid references on public drawings
  using display-only overrides.

The in-session run path exists in `core/engine_runner.py`, but it has not been
verified in a real QGIS profile. Until it is, write the configuration in the
panel and run the kit with `run.bat`.

## Install for development

Copy this `site_assessment` folder into your QGIS Python plugins folder. A
common location on Windows is:

```text
%APPDATA%\QGIS\QGIS3\profiles\default\python\plugins\site_assessment
```

Then enable **Preliminary Site Assessment** in the QGIS Plugin Manager. QGIS
looks for plugin folders in that directory; keeping the folder name
`site_assessment` matches the package name in the code.

## How the plugin finds the kit

The plugin looks for the portable kit one or two folders above the plugin
folder. If you install the plugin somewhere else, choose one of these:

- set the `PSA_ENGINE_ROOT` environment variable to the kit folder; or
- put a one-line `engine_root.txt` in the plugin folder containing the path to
  the kit folder (the folder with `run.py`, `engine.py` and `templates/`).

## Plain-language input guide

| Question | Where to find it |
| --- | --- |
| What is the site called? | You supply this. Use a neutral name for public copies. |
| What is the known corner? | A surveyor plan, a GNSS reading (a satellite positioning fix) or a measured DXF point. |
| Which DXF holds the boundary and footprint? | The measured CAD file supplied by the user. |
| What is the Open Buildings cell? | The downloaded S2 cell (one tile of the dataset) covering the site and surroundings. |
| Are ground levels available? | A 3D contour DXF, a DEM (digital elevation model), or neither. |
| What should be hidden on drawings? | Coordinates and grid points can be replaced with display text. |

## What the plugin writes

It writes a portable `site.yml` with the same sections the kit expects:
`project`, `survey`, `analysis`, `environment`, `field_evidence`, `outputs`
and `rules`. Paths are written as portable relative paths where possible, and
display overrides are stored under `project`.

## What is deliberately not included

- No statutory setback numbers.
- No invented floor levels, flood levels, water-table readings or neighbour
  heights.
- No claim that the tool is a survey or an approval.
- No client data in this repository.

## Testing

The core code has no QGIS dependency, so the tests run from the command line.
From the `qgis_plugin` folder:

```bat
C:\OSGeo4W\bin\python-qgis.bat -m unittest discover -s tests -v
```

The tests cover config writing, validation, engine discovery and log
streaming. They do not exercise the Qt interface inside QGIS.

## Metadata note

`metadata.txt` uses the GitHub identity `Oluwatob1loba` and the repository
name `preliminary-site-assessment`. If the repository is named differently,
change `repository` and `tracker` before publishing to the QGIS plugin
repository.

See `../../docs/PLUGIN_ARCHITECTURE.md` for the design of the in-process engine
adapter and the structure of the plugin folders.

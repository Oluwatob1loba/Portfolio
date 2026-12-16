# Preliminary Site Assessment plugin

A small QGIS plugin scaffold for people who do not want to hand-edit a YAML file before running a site assessment.

## What it does now (Phase 1 scaffold)

- Opens a guided panel from the QGIS Vector menu.
- Asks for measured inputs in plain English.
- Checks that required files exist and numbers are numbers.
- Writes a `site.yml` for the portable assessment kit.
- Lets the user hide coordinates and wind-grid references on public drawings using display-only overrides.

An in-session run path exists in `core/engine_runner.py`, but it has not been verified in a real QGIS profile. Until it is, write the config in the panel and run the kit with `run.bat`.

## Install for development

Copy this `site_assessment` folder into your QGIS Python plugins folder, for example:

```text
%APPDATA%\QGIS\QGIS3\profiles\default\python\plugins\site_assessment
```

Then enable **Preliminary Site Assessment** in QGIS Plugin Manager.

The plugin looks for the portable kit one or two folders above the plugin folder. If you install the plugin somewhere else, either set `PSA_ENGINE_ROOT` or put a one-line `engine_root.txt` in the plugin folder containing the path to the kit folder (the folder with `run.py`, `engine.py` and `templates/`).

`metadata.txt` uses the GitHub identity `Oluwatob1loba` and the repository name `preliminary-site-assessment`. If the repository is named differently, change `repository` and `tracker` before publishing.

## Plain-language input guide

| Question | Where to find it |
|---|---|
| What is the site called? | User supplies this. Use a neutral name for public copies. |
| What is the known corner? | A surveyor plan, GNSS reading or measured DXF point. |
| Which DXF holds the boundary and footprint? | The measured CAD file supplied by the user. |
| What is the Open Buildings cell? | The downloaded S2 cell covering the site and surroundings. |
| Are ground levels available? | A 3D contour DXF, a DEM, or neither. |
| What should be hidden on drawings? | Coordinates and grid points can be replaced with display text. |

## What is deliberately not included

- No statutory setback numbers.
- No invented floor levels, flood levels, water-table readings or neighbour heights.
- No claim that the tool is a survey or an approval.
- No client data in this repository.

## Testing

The core code has no QGIS dependency:

```bat
cd qgis_plugin
"C:\OSGeo4W\bin\python.exe" -m unittest discover -s tests -v
```

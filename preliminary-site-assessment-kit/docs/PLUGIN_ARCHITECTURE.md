# Plugin architecture

The QGIS plugin is a thin guided front end to the portable assessment kit. It
does not try to replace the engine or hide it; its job is to collect the inputs
in plain language, check them, and write the `site.yml` file that the kit
already understands.

QGIS is the open-source desktop GIS (geographic information system) that the
kit uses to build its maps and drawings. The plugin runs inside QGIS and uses
Qt, the interface toolkit QGIS is built on, for its panel.

## Layers

```text
QGIS panel (ui/dock_widget.py)
    -> plain-language fields
    -> validation (core/validator.py)
    -> config writer (core/config_writer.py)
    -> site.yml
    -> portable batch engine (engine.py + run.py)
    -> PDFs, GPKG layers, QGIS project
```

A GPKG layer is a GeoPackage layer, a single-file spatial database that QGIS
reads like a shapefile but keeps several layers in one file.

## Current status

The plugin is a Phase 1 scaffold: it collects inputs, checks required files and
numbers, and writes `site.yml`. The in-session run path exists in code but has
not been verified in a real QGIS profile. Until that click-through is done, the
supported route is to write the configuration in the panel and run the kit with
`run.bat`.

## Why the engine runs in one process

On this Windows OSGeo4W build (the Windows distribution that bundles QGIS and
its libraries), two simpler approaches failed:

- spawning a second Python process could not resolve the Qt DLLs (the shared
  Qt libraries the interface needs);
- creating a second `QgsApplication` in the same process crashed.

The portable engine therefore does its QGIS work in one process and one
application instance. The plugin respects that boundary. `core/engine_runner.py`
imports `run.py` in the current interpreter, redirects stdout and stderr into
the dock log, and restores the interpreter state when the run ends. No child
process and no second `QgsApplication` is created.

The generated QGIS build script uses a local `QgsProject()` rather than
`QgsProject.instance()`. A `QgsProject` object is the in-memory container for a
QGIS project; using a fresh local one means a run from the plugin does not
clear the user's active project. The batch launcher produces the same output
files.

## Plugin structure

| Path | Role |
| --- | --- |
| `metadata.txt` | Plugin Manager metadata. Uses the `Oluwatob1loba` GitHub identity; change the repository name if the final repo name differs |
| `__init__.py` | Provides `classFactory(iface)`, the entry point QGIS calls to load the plugin |
| `mainPlugin.py` | Menu action, dock widget and message boxes |
| `ui/dock_widget.py` | The panel and file browsers |
| `core/fields.py` | Field names and plain-language labels |
| `core/validator.py` | Non-QGIS checks |
| `core/config_writer.py` | Writes a portable `site.yml` |
| `core/engine_runner.py` | In-process engine adapter and log capture |
| `engine_root.txt` | Optional local pointer to the portable kit when the plugin is installed outside it |
| `help/index.html` | Bundled help |
| `LICENSE` | Required by the QGIS plugin directory |

## Design rules

- Keep all QGIS imports inside `mainPlugin.py` and `ui/`. The rest stays pure
  Python so it can be tested without opening QGIS.
- Keep validation and config writing in `core/` and cover them with unit tests.
- Do not add statutory numbers to the interface.
- Do not write a client name or coordinate into a public example; use the
  display overrides described in `NAMING_AND_DISCLOSURE.md`.
- New metrics must be added to the engine before promoting a `needs_metric`
  heuristic into an active rule.

## Testing

The core code has no QGIS dependency. From the `qgis_plugin` folder:

```bat
C:\OSGeo4W\bin\python-qgis.bat -m unittest discover -s tests -v
```

The 8 tests cover config writing, validator checks, engine discovery through
`PSA_ENGINE_ROOT` and the pointer file, and log streaming line handling.

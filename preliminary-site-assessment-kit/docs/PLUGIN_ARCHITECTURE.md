# Plugin architecture

The plugin is a thin guided front end, not a replacement for the portable engine.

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

## How in-QGIS execution works

Status: scaffolded. The GUI click-through in a real QGIS profile has not been verified; until it is, the supported route is to write the config in the panel and run the kit with `run.bat`.

On this Windows OSGeo4W build, spawning a second Python process could not resolve Qt DLLs, and creating a second `QgsApplication` in the same process crashed. The portable engine therefore runs QGIS work in one process and one application instance.

The plugin respects that boundary. `core/engine_runner.py` imports `run.py` in the current interpreter, redirects stdout and stderr into the dock log, then restores the interpreter state when the run ends. No child process and no second `QgsApplication` is created.

The generated QGIS build script now uses a local `QgsProject()` instead of `QgsProject.instance()`. This means a run from the plugin does not clear the user's active project. The batch launcher produces the same output files.

## QGIS plugin structure

- `metadata.txt`: Plugin Manager metadata. Uses `Oluwatob1loba`; change the repository name if the final GitHub repo name differs.
- `__init__.py`: provides `classFactory(iface)`.
- `mainPlugin.py`: menu action, dock widget and message boxes.
- `ui/dock_widget.py`: the panel and file browsers.
- `core/fields.py`: field names and plain-language labels.
- `core/validator.py`: non-QGIS checks.
- `core/config_writer.py`: writes a portable `site.yml`.
- `core/engine_runner.py`: in-process engine adapter and log capture.
- `engine_root.txt`: optional local pointer to the portable kit when the plugin is installed outside it.
- `help/index.html`: bundled help.
- `LICENSE`: required by the QGIS plugin directory.

## Design rules

- Keep all QGIS imports inside `mainPlugin.py` and `ui/`.
- Keep validation and config writing pure Python so they can be tested outside QGIS.
- Do not add statutory numbers to the UI.
- Do not write a client name or coordinate into a public example; use display overrides.
- New metrics must be added to the engine before promoting a `needs_metric` heuristic into an active rule.

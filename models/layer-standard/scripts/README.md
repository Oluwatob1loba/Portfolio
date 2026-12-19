# Layer Standard & Level Tagging scripts

Three macros that go with the Layer Standard & Level Tagging page. They are a
working start, not a complete standard.

- `complete_layer_system.py` builds the 66-layer table in Rhino: 20 General, 41
  Architecture and 5 Structure layers, each with a print width, linetype and
  screen colour, and print colour set to black.
- `interactive_level_tagging.py` tags selected objects with `Level` and
  `Elevation` as Attribute User Text.
- `build_all_layers.FCMacro` builds the same layer table in FreeCAD as Draft
  layers.

## Rhino

Open Rhino, run `ScriptEditor`, create a new Python script, paste the file and
press Play. For the tagging tool you can add a command alias that runs the file,
for example:

```
! _-RunPythonScript "C:\RhinoScripts\TagLevel.py"
```

## FreeCAD

Go to Macro -> Macros... -> Create, name it `BuildAllLayers`, paste the macro
and run it. FreeCAD has its own architectural workbench, so this macro only
carries the layer table across.

## Notes

- Layer names follow the discipline-prefix pattern used in NCS/AIA layer
  standards. Print widths follow the ISO 128 line-weight series, from 0.13 to
  0.50 mm.
- The standard is still being expanded. The layer table and level tagging are
  separate tools.

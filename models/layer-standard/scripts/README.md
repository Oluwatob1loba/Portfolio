# Layer Standard & Level Tagging scripts

These three macros go with the
[Layer Standard & Level Tagging page](../../../models/layer-standard.html).
They are a working start, not a finished standard: the layer table covers the
main drawing groups and the level tool does one job well, and both are meant
to grow with the work.

The aim is practical. Starting a Rhino model from the same layer table every
time saves setting up line weights and colours by hand, and keeping floor
information on the objects instead of in the layer names avoids a separate
layer tree for every storey.

## The files

| File | Runs in | What it does |
| --- | --- | --- |
| `complete_layer_system.py` | Rhino (Python) | Creates or updates 66 layers across General, Architecture and Structure, each with a print width, linetype and screen colour, and sets print colour to black |
| `interactive_level_tagging.py` | Rhino (Python) | Asks for a level name and elevation, then writes them as Attribute User Text on the selected objects |
| `build_all_layers.FCMacro` | FreeCAD | Creates the same 66 layers as Draft layers with matching line colour, line width and draw style |

## The idea behind the standard

There are two separate problems here, and the tools solve them separately.

**One layer table for the whole model.** In CAD, layers are how you organise
what gets drawn and how it prints. When every drawing uses the same named
layers, a wall drawn in one session lands on the same layer as a wall drawn in
another, and its line weight and colour already carry meaning before anyone
opens the properties panel. The table uses a discipline prefix, a major group
and a minor qualifier: `A-WALL-EXT` is architecture, wall, exterior;
`S-COLS` is structure, columns; `G-ANNO-TEXT` is general, annotation, text.

**Levels stored on objects, not in layers.** A common habit is to make a layer
for each floor, such as `A-WALL-1F` and `A-WALL-2F`. That doubles the layer
tree and turns a simple change to wall styling into an edit on every floor's
copy. Here the layer stays `A-WALL-EXT` on every storey, and each object
carries two pieces of custom text called Attribute User Text (key and value
pairs saved with the object): `Level` and `Elevation`. A column on Level 01 is
still on `S-COLS`; its level lives on the object. Filtering a floor then means
selecting by that property instead of hunting through layers.

The trade-off is worth stating plainly: Rhino does not automatically hide or
cut a floor from those tags. The tag records the information in a consistent
place; any view filtering, schedules or drawing automation still has to read
it. The elevation is stored as text too, so if geometry moves, the tag has to
be updated by running the tool again.

## What the layer table encodes

**Names.** There are 66 layers: 20 General, 41 Architecture and 5 Structure.
The naming pattern follows the discipline-prefix convention used in NCS/AIA
layer standards (NCS is the US National CAD Standard; the AIA is the American
Institute of Architects, whose CAD layer guidelines use the same pattern).
This is a compact working subset of that convention, not the full list.

**Print widths.** Five pen weights follow the ISO 128 line-weight series, a
standard set of line thicknesses for technical drawings measured in millimetres
on the printed sheet:

| Code | Width | Used for |
| --- | --- | --- |
| A | 0.50 mm | Heavy cut elements: exterior walls, floor and roof slabs, columns |
| B | 0.35 mm | Major elements: interior walls, stairs, doors, windows, core |
| C | 0.25 mm | Medium elements: furniture, ceilings, roofs, section and revision marks |
| D | 0.18 mm | Light elements: dimensions, text, hidden and above lines |
| E | 0.13 mm | Fine elements: hatches, swings, guides, sketch and option layers |

On screen the layers can look alike because a pixel does not have a reliable
physical width. Print width is what controls the printed sheet, which is why
the Layers panel lists it in its own column.

**Linetypes and colours.** Most layers are Continuous, with Hidden for
elements above the cut, Center for grid lines, and DashDot for boundaries and
utilities. Rhino falls back to Continuous if a named linetype is missing from
the document. Screen colours separate layers while modelling (orange exterior
walls, crimson interior walls, cyan glazing, yellow grid, and so on), while
print colour is forced to black so the printed set stays consistent.

## Running the Rhino scripts

For the layer table:

1. Open Rhino and type `ScriptEditor` in the command line.
2. Create a new Python script and paste `complete_layer_system.py` into it.
3. Press Play. The script creates any layer that does not exist yet and sets
   the width, linetype, colour and print colour on every layer in the table,
   so running it again on an existing model updates the table instead of
   duplicating it.

For level tagging:

1. Open `interactive_level_tagging.py` in the ScriptEditor and press Play, or
   run it through a command alias.
2. Select the objects you want to tag (select them first, or pick them when
   prompted) and press Enter.
3. Enter the level name, for example `GF`, `01` or `02`, and the elevation in
   millimetres. Both prompts have defaults (`GF` and `0`).
4. The command line confirms how many objects were tagged. Select one and open
   Properties to see `Level` and `Elevation` under Attribute User Text.

To run the tagging tool as a command, add an alias in Rhino under Options >
Aliases with this command macro, changing the path to wherever you saved the
file:

```text
! _-RunPythonScript "C:\RhinoScripts\TagLevel.py"
```

If you launch the file through an alias, Rhino may run it with IronPython (the
Python 2 engine built into Rhino). The script only uses `rhinoscriptsyntax`,
which works in both that engine and the ScriptEditor's newer Python.

## Running the FreeCAD macro

1. In FreeCAD, go to Macro > Macros... > Create and name it `BuildAllLayers`.
2. Paste `build_all_layers.FCMacro` into the macro editor and run it.
3. The macro builds the layers in the active document, or creates a document
   called `FC_Template_A_v1.0` if none is open.

FreeCAD already has its own architectural and BIM workbench (its built-in set
of building tools), so this macro does not try to reproduce that. It only
carries the same layer table across, with FreeCAD's own linetype names
(`Solid`, `Dashed`, `Dashdot`).

## How to verify

- In Rhino, open the Layers panel and check that the General, Architecture and
  Structure groups are present, that the Print Width column shows the five
  values and that Print Color is black.
- Select an object you tagged and confirm `Level` and `Elevation` appear in
  Attribute User Text. The gallery on the page shows a column on `S-COLS` with
  `Level 01` at `3200` and an upper slab on `A-FLOR-SLAB` with `Level 02` at
  `6400`.
- In FreeCAD, draw a line and drag it onto `A-WALL-EXT`; it should take the
  layer's orange colour and heavier width.

## How to extend the table

The layer list is a plain list of tuples near the top of each script. In the
Rhino script, each entry is `(name, pen_code, linetype, screen_colour)`, where
`pen_code` is a key in the `PENS` dictionary. Add an entry, choose the pen
code and linetype, and run the script again; existing layers are updated and
new ones are created. In the FreeCAD macro the tuple is `(name, width, colour,
linetype)`, with colour as RGB values between 0 and 1. Keep the names and
widths the same in both files so the two tools stay in step.

## Limits

- The table is a working subset for architectural drawings. It does not cover
  every NCS/AIA layer, and it is not a certified standard.
- There is no sheet setup, title block, view template or plot style in these
  files; those are drawing tasks, not layer tasks.
- Level tagging stores `Level` and `Elevation` as text on objects. It does not
  create floors, sections, schedules or automatic filtering, and it does not
  measure the geometry. Re-run it if objects move.
- The FreeCAD macro sets up layers only. Level tagging is Rhino-only for now.
- Screen colours are for working in the viewport; they are not a render
  material system.

## Standards referenced

The naming pattern is borrowed from NCS/AIA layer conventions, and the print
widths sit on the ISO 128 line-weight series. Both are references for the
conventions used here, not a claim of compliance with those standards.

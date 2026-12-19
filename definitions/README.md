# Grasshopper definitions

This folder holds the five Grasshopper definitions shown on the
[Parametric Studies page](../computational.html). Grasshopper is the visual
programming add-on that runs inside Rhino: you place components (small boxes
that each do one job) on a canvas and join their inputs and outputs with wires,
so a change at the left flows through the chain to the geometry on the right.

Each definition has its own folder containing three things:

- the `.gh` file, opened in Rhino 8 with Grasshopper 1.0;
- a screenshot of the canvas, named `<definition>-def.png` or `.webp`;
- a `README.md` that explains what the definition builds and how to rebuild or
  check it.

## The five definitions

| Definition | Project | File | What it builds |
| --- | --- | --- | --- |
| [Window Railings](villa-savoye-window-railings/README.md) | Villa Savoye | `villa-savoye-window-railings.gh` | A row of vertical round bars along a window sill curve |
| [Garage Door Panels](villa-savoye-garage-door-panels/README.md) | Villa Savoye | `villa-savoye-garage-door-panels.gh` | A curve split into panel-width segments with a small joint between them |
| [Pilotis Grid](pilotis-grid/README.md) | Villa Savoye | `pilotis-grid.gh` | Candidate column points from a rectangular footprint, culled to the footprint and extruded into round columns |
| [Privacy Screen](townhouse-voronoi-privacy-screen/README.md) | Townhouse | `townhouse-voronoi-privacy-screen.gh` | A Voronoi cell pattern turned into a thick perforated screen |
| [Security Grilles](security-grilles/README.md) | As-Built Study | `security-grilles.gh` | Evenly spaced horizontal bars inside the existing steel frames |

## Opening and running a definition

1. Open Rhino 8 and type `Grasshopper` in the command line to open the canvas.
2. Open the `.gh` file from Grasshopper's File menu.
3. Check the geometry inputs. A `Curve` or `Box` parameter is not storing a
   shape inside the file; it points at geometry in the open Rhino document.
   Right-click the parameter and choose Set one Curve or Set one Box to point
   it at your own geometry.
4. Move the sliders to change the result. Each README lists the saved values.
5. When the preview looks right, bake it (right-click the final component and
   choose Bake). Baking turns the preview into ordinary Rhino geometry that
   stays in the document after Grasshopper closes.

Most values in these files are in centimetres, because that is the unit of the
Rhino model they were built for. Each README states the unit it relies on, so
check your own document units before copying a value across.

## How the guides are organised

All five READMEs follow the same order so you can compare them or jump to the
part you need:

1. **What it does.** The input, the output and the controls in plain language.
2. **The chain.** A text diagram of the component order.
3. **Step by step.** Each component, its ribbon path (for example `Curve →
   Division` means the Curve tab, then the Division panel), what goes into each
   input and what comes out.
4. **Settings.** The saved slider values and what each one changes.
5. **Check your work.** Values or counts to test against, so you know early if
   something is wired wrong.
6. **Limits.** What the definition does not do.

[Pilotis Grid](pilotis-grid/README.md) is the longest guide. It grew out of a
build log, so it also carries a checkpoint table and a bug journal that records
the mistakes made along the way and how each one was found. The other four
guides are shorter but follow the same structure.

## Shared limits

These are geometry studies. They show how a form is put together and how its
parameters behave; none of them checks structural capacity, daylight, privacy,
cost or compliance. Each README lists the specific limits of its own
definition.

The models and definitions were built as separate studies: the base Rhino model
stays as its own file and each definition reads from it rather than replacing
it.

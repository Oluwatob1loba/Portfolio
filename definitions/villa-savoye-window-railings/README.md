# Window Railings

This definition builds the row of vertical round bars that stands along the
sill of a Villa Savoye window. It is the shortest definition in the folder,
which makes it a useful first read: one curve goes in, four sliders shape the
row, and a set of round bars comes out.

File: `villa-savoye-window-railings.gh`. Built in Rhino 8 (Grasshopper 1.0).

![Definition](villa-savoye-window-railings-def.png)

## Before you start

Grasshopper is the visual-programming add-on that runs inside Rhino. You build
a definition on a canvas by placing components (boxes that each perform one
operation) and joining them with wires, so data flows from left to right.
Number sliders hold values you can change, and a Panel wired to an output
prints what that output contains, which is the quickest way to check a step.
Baking means turning preview geometry into ordinary Rhino objects that stay in
the file.

This guide names every component and its ribbon path. A path such as
`Curve → Division` means the Curve tab, then the Division panel, which is how
you find the component on the Grasshopper toolbar. You can rebuild the
definition from an empty canvas by following the steps in order, or use them to
check a file that is already wired.

## What it does

You point the definition at the curve that follows the edge of the window sill.
It makes a copy of that curve 10 cm to one side, so the row moves from the
edge of the sill to its centre. It then drops a point every 20 cm along the
copy, draws a vertical line 270 cm tall at each point, and turns each line into
a round bar with a 3 cm radius, or 6 cm across.

Four sliders control the result: Offset Dist (10), Divis Dist (20), Length
(270) and Pipe Rad (3). The values are in centimetres, the unit of the Rhino
file.

## The chain in one picture

```text
Rhino curve
  └── Offset Curve (Offset Dist 10) ──► a parallel curve at the sill centre
        └── Divide Distance (Divis Dist 20) ──► points along it
              └── Line SDL (start = each point, direction = Unit Z, length = Length 270)
                    ──► one vertical line per point
                    └── Pipe (Pipe Rad 3) ──► round bars
```

## Step by step

1. **Reference the curve.** Component: `Curve` parameter (Params → Geometry).
   Right-click it, choose Set one Curve, and click the curve along the sill
   edge in Rhino. This is the only thing the definition takes from the model;
   everything after it is generated.
2. **Offset it.** Component: `Offset Curve` (Curve → Util). Wire the curve into
   C and the Offset Dist slider (10) into D. Leave Plane and Corners empty. You
   get a copy of the curve 10 cm to one side, which moves the row from the sill
   edge to its centre so the bars stand on the sill rather than hang off the
   edge. If the copy lands on the wrong side, reverse the curve direction in
   Rhino with the `Dir` command, or give the slider a negative range.
3. **Mark the bar positions.** Component: `Divide Distance` (Curve → Division).
   Wire the offset curve into C and the Divis Dist slider (20) into D. It
   starts at the beginning of the curve and drops a point every 20 cm along it.
   Only the P (Points) output is used. The last gap comes out shorter than
   20 cm unless the curve length divides evenly.
4. **Choose a direction.** Component: `Unit Z` (Vector → Vector). It outputs a
   vector (a direction arrow) of length 1 pointing straight up. The length is
   not used here; only the direction matters, and because the direction is
   fixed, every bar stays vertical even where the sill curve bends.
5. **Draw a line at every point.** Component: `Line SDL` (Curve → Primitive).
   Wire the points into S (start), `Unit Z` into D (direction) and the Length
   slider (270) into L. You get one vertical line per point, 270 cm tall. The
   lines start at the height of your reference curve, so draw that curve at the
   level where the railing should begin.
6. **Give the lines thickness.** Component: `Pipe` (Surface → Freeform). Wire
   the lines into C and the Pipe Rad slider (3) into R. Leave Caps empty. Each
   line becomes a round bar 6 cm across.

## Settings

| Slider | Saved value | What it changes |
| --- | --- | --- |
| Offset Dist | 10 cm | How far the row of bars sits in from the sill edge. |
| Divis Dist | 20 cm | Spacing between bars. Halve it and you get roughly twice as many. |
| Length | 270 cm | Height of each bar. |
| Pipe Rad | 3 cm | Radius of each bar (the diameter is double). |

## Check your work

Plug a Panel into the Points output of `Divide Distance`. For an open curve you
should see the curve length divided by 20, rounded down, plus one point.
`Line SDL` and `Pipe` should show the same count. Change Divis Dist to 40 and
the count should roughly halve.

## Limits

- Bars only. There are no top or bottom rails, fixings or glazing.
- The bars are always vertical, whatever the curve does, and the offset works
  best on a curve that lies flat.
- The leftover length at the end of the curve is not shared out. It shows up as
  one shorter gap.
- The geometry lives in Grasshopper until you bake it (right-click `Pipe`,
  choose Bake).

A rendered view, both definition images and a short animation are on the
[Parametric Studies page](../../computational.html#villa-savoye-window-railings).

# Window Railings

Grasshopper definition for the window railings of the Villa Savoye.
File: `villa-savoye-window-railings.gh`. Built in Rhino 8 (Grasshopper 1.0).

![Definition](villa-savoye-window-railings-def.png)

**Start here.** Grasshopper is the visual-programming add-on that runs inside Rhino. You build a definition by placing boxes called components on a canvas and joining them with wires, so data flows from left to right. Double-click empty canvas and type a component's name to add it. Number sliders hold the values you want to change, and a Panel wired to any output shows what that output contains. This README names every component, says what goes in and comes out, and gives values to check against, so you can rebuild the definition from an empty canvas.

## What it does

You point it at the curve that follows the edge of the window sill. It gives back a row of upright round bars standing along it, set in from the edge, at the centre of the sill. Four sliders control the result: how far the row sits from the curve (Offset Dist), how far apart the bars are (Divis Dist), how tall they are (Length) and how thick (Pipe Rad). The values saved in the file are 10, 20, 270 and 3, in centimetres, which is the unit of the Rhino file.

## The chain in one picture

```
Rhino curve
  └── Offset Curve (Offset Dist) ──► a parallel curve
        └── Divide Distance (Divis Dist) ──► points along it
              └── Line SDL (start = each point, direction = Unit Z, Length)
                    ──► one vertical line per point
                    └── Pipe (Pipe Rad) ──► round bars
```

## Step by step

1. **Reference the curve.** Component: `Curve` parameter (Params → Geometry). Right-click it, choose Set one Curve, and click the curve along the sill edge in Rhino. This is the only thing the definition takes from the model; everything else is generated.
2. **Offset it.** Component: `Offset Curve` (Curve → Util). Wire the curve into C and the Offset Dist slider (10) into D. Leave Plane and Corners empty. This makes a copy of the curve 10 cm to one side, which moves the line from the edge of the sill to its centre, so the bars stand on the sill and not on its edge. If the copy lands on the wrong side, reverse the curve in Rhino (Dir command) or give the slider a negative range.
3. **Mark the bar positions.** Component: `Divide Distance` (Curve → Division). Wire the offset curve into C and the Divis Dist slider (20) into D. It starts at the beginning of the curve and drops a point every 20 cm along it. Only the P (Points) output is used. The last gap is shorter than 20 cm unless the curve length divides evenly.
4. **Choose a direction.** Component: `Unit Z` (Vector → Vector). It outputs a vector of length 1 pointing straight up. Only its direction matters here.
5. **Draw a line at every point.** Component: `Line SDL` (Curve → Primitive). Wire the points into S (start), `Unit Z` into D (direction) and the Length slider (270) into L. You get one vertical line per point, 270 cm tall. The lines start at the height of your reference curve, so draw that curve at the level where the railing should start.
6. **Give the lines thickness.** Component: `Pipe` (Surface → Freeform). Wire the lines into C and the Pipe Rad slider (3) into R. Leave Caps empty. Each line becomes a round bar 6 cm across.

## Settings

| Slider | Saved value | What it changes |
| --- | --- | --- |
| Offset Dist | 10 cm | How far the row of bars sits in from the sill edge. |
| Divis Dist | 20 cm | Spacing between bars. Halve it and you get roughly twice as many. |
| Length | 270 cm | Height of each bar. |
| Pipe Rad | 3 cm | Radius of each bar (diameter is double). |

## Check your work

Plug a Panel into the Points output of `Divide Distance`. For an open curve you should see the curve length divided by 20, rounded down, plus one point. `Line SDL` and `Pipe` should show the same count. Change Divis Dist to 40 and the count should roughly halve.

## Limits

- Bars only. There are no top or bottom rails, fixings or glazing.
- The bars are always vertical, whatever the curve does, and the offset works best on a curve that lies flat.
- The leftover length at the end of the curve is not shared out. It shows up as one shorter gap.
- The geometry lives in Grasshopper until you bake it (right-click `Pipe`, choose Bake).

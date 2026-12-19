# Garage Door Panels

This definition turns the curve running along a Villa Savoye garage opening
into a row of flat panel segments with a narrow joint between them. The curved
door line is approximated by straight chords, each chord is shortened about its
midpoint, and the 3D panels are then built from those segments in Rhino.

File: `villa-savoye-garage-door-panels.gh`. Built in Rhino 8 (Grasshopper 1.0).

![Definition](villa-savoye-garage-door-panels-def.png)

## Before you start

Grasshopper is the visual-programming add-on that runs inside Rhino. A
definition is a canvas of components (small boxes that each do one operation)
joined by wires; data travels from left to right. Sliders hold the numbers you
want to change, and a Panel wired to any output shows what is passing through
it. Baking turns the preview into real Rhino geometry.

If you are new to Grasshopper, read the component names with their ribbon
paths: `Curve → Division` means open the Curve tab and look in the Division
panel. The steps below give the path for every component, the values saved in
the file and what to expect at each stage.

## What it does

You give the definition a curve that follows the length of the garage opening.
It puts a point every 82 units along that curve and joins the points with
straight lines, so the smooth opening becomes a chain of flat panels. It then
splits the chain into individual segments and shrinks each one by 1% in the Y
direction about its own midpoint. That small shrink opens a joint between
neighbouring panels so they read as separate pieces rather than one continuous
strip.

Two sliders drive the result: the panel width (82) and the shrink factor
(0.99). A fixed value of 0.5 on `Point On Curve` picks the middle of each
segment as the point the shrink pivots on. The definition stops at line
segments. The solid panels are built in Rhino after baking.

## The chain in one picture

```text
Rhino curve
  └── Divide Distance (82) ──► points along the curve
        └── PolyLine ──► straight lines joining the points
              └── Explode ──► one segment per panel
                    ├── Point On Curve (0.5) ──► the midpoint of each segment
                    └── Scale NU (Scale Y = 0.99, about each midpoint)
                          ──► panels pulled slightly apart
```

## Step by step

1. **Reference the curve.** Component: `Curve` parameter (Params → Geometry).
   Right-click, choose Set one Curve, and click the curve in Rhino. This is the
   only geometry the definition reads from the model.
2. **Cut it into panel widths.** Component: `Divide Distance` (Curve →
   Division). Wire the curve into C and a Number Slider (82) into D. It places
   a point at the start of the curve and another every 82 units along it. Only
   the P (Points) output is used. The final piece comes out shorter unless the
   curve length divides evenly.
3. **Join the points with straight lines.** Component: `PolyLine` (Curve →
   Spline). Wire the points into V and leave Closed empty. The curve is now a
   chain of straight chords between the points. This is the step that turns a
   curved door line into flat panels; the smaller the width in step 2, the more
   closely the chords follow the original curve.
4. **Split it into pieces.** Component: `Explode` (Curve → Util). Wire the
   polyline into C and leave Recursive empty. The S (Segments) output contains
   one straight segment per panel. For N points you get N minus 1 segments.
5. **Find the middle of each piece.** Component: `Point On Curve` (Curve →
   Analysis). Wire the segments into C and set the parameter to 0.5. It returns
   the midpoint of every segment. When a point is connected to a Plane input,
   Grasshopper turns it into a plane at that point, which is what lets the next
   step pivot there.
6. **Shrink each piece about its middle.** Component: `Scale NU` (Transform →
   Affine). Wire the segments into G (Geometry) and the midpoints into P
   (Plane). Wire the Number Slider (0.99) into Scale Y. Leave Scale X and Scale
   Z empty so they stay at 1. Each segment is shortened by 1% in the Y direction
   about its own midpoint, so neighbouring pieces pull apart and a small joint
   opens between them. Shrinking about the midpoint keeps the joint even on
   both sides instead of pulling the whole panel toward one end.
7. **Build the panels in Rhino.** Bake the segments (right-click `Scale NU`,
   choose Bake) and build the 3D panels from them in Rhino.

## Settings

| Control | Saved value | What it changes |
| --- | --- | --- |
| Number Slider (into Divide Distance) | 82 | Panel width, measured along the curve. |
| Parameter (on Point On Curve) | 0.5 | Where on each segment the scaling pivots. 0.5 is the middle. |
| Number Slider (into Scale Y) | 0.99 | How much each segment shrinks in Y. Lower means a bigger joint. |

## Check your work

Plug a Panel into the Points output of `Divide Distance`, then into the
Segments output of `Explode`. The segment count should be one less than the
point count. Try 41 in the width slider and the number of panels should roughly
double.

## Limits

- The output is a set of line segments. The 3D panels are made in Rhino after
  baking.
- The shrink acts along the world Y direction only. A segment running along Y
  opens the full joint; a segment running along X does not move at all. How
  even the joints look depends on which way the curve runs. A different
  direction would need a different scaling axis.
- A curved door is approximated by flat panels. The panel width controls how
  close the approximation gets.
- The leftover length at the end of the curve is not shared out. It shows up as
  one shorter panel.

A rendered view, both definition images and a short animation are on the
[Parametric Studies page](../../computational.html#villa-savoye-garage-door-panels).

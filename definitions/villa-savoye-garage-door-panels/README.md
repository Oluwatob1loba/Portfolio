# Garage Door Panels

Grasshopper definition for the garage door panels of the Villa Savoye.
File: `villa-savoye-garage-door-panels.gh`. Built in Rhino 8 (Grasshopper 1.0).

![Definition](villa-savoye-garage-door-panels-def.png)

**Start here.** Grasshopper is the visual-programming add-on that runs inside Rhino. You build a definition by placing boxes called components on a canvas and joining them with wires, so data flows from left to right. Double-click empty canvas and type a component's name to add it. Number sliders hold the values you want to change, and a Panel wired to any output shows what that output contains. This README names every component, says what goes in and comes out, and gives values to check against, so you can rebuild the definition from an empty canvas.

## What it does

You point it at a curve running along the length of the garage opening. It splits that curve into pieces of a set width, one per panel, and shrinks each piece slightly about its own midpoint, so that neighbouring panels do not touch. Two sliders drive it: the panel width (82) and the shrink factor (0.99). A third value, 0.5, picks the point on each piece that the shrinking pivots on, which is its middle. The definition ends at line segments. The 3D panels are built in Rhino from those segments after baking.

## The chain in one picture

```
Rhino curve
  └── Divide Distance (82) ──► points along the curve
        └── PolyLine ──► straight lines joining the points
              └── Explode ──► one segment per panel
                    ├── Point On Curve (0.5) ──► the midpoint of each segment
                    └── Scale NU (Scale Y = 0.99, about each midpoint)
                          ──► panels pulled slightly apart
```

## Step by step

1. **Reference the curve.** Component: `Curve` parameter (Params → Geometry). Right-click, choose Set one Curve, and click the curve in Rhino.
2. **Cut it into panel widths.** Component: `Divide Distance` (Curve → Division). Wire the curve into C and a Number Slider (82) into D. It puts a point at the start of the curve and another every 82 units along it. Only the P (Points) output is used. The last piece is shorter unless the curve length divides evenly.
3. **Join the points with straight lines.** Component: `PolyLine` (Curve → Spline). Wire the points into V and leave Closed empty. The curve is now replaced by straight chords between the points. This is the step that turns a curved door line into flat panels, and the smaller the width in step 2, the closer the chords follow the curve.
4. **Split it into pieces.** Component: `Explode` (Curve → Util). Wire the polyline into C and leave Recursive empty. The S (Segments) output is one straight segment per panel. For N points you get N minus 1 segments.
5. **Find the middle of each piece.** Component: `Point On Curve` (Curve → Analysis). Wire the segments into C and set the parameter to 0.5. It returns the midpoint of every segment. Grasshopper turns a point plugged into a Plane input into a plane at that point, so the next step can pivot there.
6. **Shrink each piece about its middle.** Component: `Scale NU` (Transform → Affine). Wire the segments into G (Geometry) and the midpoints into P (Plane). Wire the Number Slider (0.99) into Scale Y. Leave Scale X and Scale Z empty, so they stay at 1. Each segment is shortened by 1% in the Y direction about its own midpoint, so neighbouring pieces pull apart and a small joint opens between them.
7. **Build the panels in Rhino.** Bake the segments (right-click `Scale NU`, choose Bake) and build the 3D panels from them in Rhino.

## Settings

| Control | Saved value | What it changes |
| --- | --- | --- |
| Number Slider (into Divide Distance) | 82 | Panel width, measured along the curve. |
| Parameter (on Point On Curve) | 0.5 | Where on each segment the scaling pivots. 0.5 is the middle. |
| Number Slider (into Scale Y) | 0.99 | How much each segment shrinks in Y. Lower means a bigger joint. |

## Check your work

Plug a Panel into the Points output of `Divide Distance`, then into the Segments output of `Explode`. The segment count should be one less than the point count. Try 41 in the width slider and the number of panels should roughly double.

## Limits

- The output is a set of line segments. The 3D panels are made in Rhino after baking.
- The shrink acts along the world Y direction only. A segment running along Y opens the full joint; a segment running along X does not move at all. How even the joints look depends on which way the curve runs.
- A curved door is approximated by flat panels. The width controls how good the approximation is.
- The leftover length at the end of the curve is not shared out. It shows up as one shorter panel.

# Security Grilles

This definition builds the repeating horizontal bars that sit inside the steel
frames of the security grilles on the measured first-floor townhouse. The
frames were modelled in Rhino; Grasshopper reads their size and steps a row of
cylindrical bars up each frame.

File: `security-grilles.gh`. Built in Rhino 8 (Grasshopper 1.0).

![Definition](security-grilles-def.webp)

## Before you start

Grasshopper is the visual-programming add-on that runs inside Rhino. A
definition is a canvas of components (boxes that each do one job) connected by
wires, with data moving from left to right. Number sliders hold the values you
can change, and a Panel wired to an output shows the values passing through.
Baking turns the preview into ordinary Rhino geometry.

This definition reads a Box rather than a single curve. If the frame in your
model is not a box, draw a bounding box around it or adjust the geometry until
a Box parameter can reference it. The values are in the model's drawing units,
so check the Rhino document units before changing them.

## What it does

You point the definition at the steel frame. It reads the frame's X, Y and Z
extents, uses the X and Y extents to fix the line the bars sit on, and uses the
frame height with the Pipe_Count and Offset sliders to work out a regular
series of heights. At each height it places a point, draws a horizontal line
along the world Y direction with the Bar_Length slider, and turns that line
into a capped round bar with the Pipe_Radius slider.

Four sliders and one Panel drive it: Pipe_Count (14), Offset (1), Bar_Length
(44 in the definition image, 41.08 in the action view), Pipe_Radius (1.0) and
a Panel holding 1 wired to Caps. Change the count and the row gains or loses
bars; change Offset and the spacing shifts slightly inside the frame.

## The chain in one picture

```text
Box (frame geometry)
  └── Deconstruct Box ──► plane and X, Y, Z intervals
        ├── Domain (X) ─┐
        ├── Domain (Y) ─┴──► fixed plan position for every bar point
        └── Domain (Z) ──► height, combined with Pipe_Count and Offset
                              └── Series ──► one height per bar
                                    └── Construct Point ──► one point per bar
                                          └── Line SDL (direction = Unit Y, length = Bar_Length)
                                                └── Pipe (radius = Pipe_Radius, caps = 1) ──► bars
```

## Step by step

1. **Reference the frame.** Component: `Box` parameter (Params → Geometry).
   Right-click it, choose Set one Box, and click the steel frame in Rhino. In
   the saved file this is the geometry inside the purple group labelled
   `READ FRAMES`.
2. **Read its extents.** Component: `Deconstruct Box` (Box → Analysis). It
   splits the box into a plane and three intervals (a range with a start and an
   end) along X, Y and Z. Two `Domain` components (Maths → Domain) break out the
   X and Y intervals; their start and end values are shown in the yellow Panel
   at the top of the canvas. Those two values fix the plan position shared by
   every bar point.
3. **Work out the heights.** The orange group labelled `Z SPACING` takes the Z
   interval of the box, combines it with the Pipe_Count and Offset sliders
   through a short chain of `Subtraction`, `Addition` and `Division` components
   (Maths → Operators), and feeds a `Series` (Sets → Sequence). Series takes a
   start, a step and a count, and outputs one height per bar. Offset adjusts
   the spacing calculation alongside Pipe_Count.
4. **Place a point at each height.** Component: `Construct Point` (Vector →
   Point). Wire the fixed X value into X coordinate, the fixed Y value into Y
   coordinate and the Series output into Z coordinate. The yellow Panel labelled
   `(4) POINTS` lists the resulting points, one for every bar.
5. **Draw a line at each point.** Components: `Unit Y` (Vector → Vector) and
   `Line SDL` (Curve → Primitive). `Unit Y` with its Factor set to 1 gives a
   unit vector (a direction arrow one unit long) along world Y. Wire the points
   into S (start), `Unit Y` into D (direction) and the Bar_Length slider into L
   (length). Each point gets a horizontal line running along Y.
6. **Turn the lines into bars.** Component: `Pipe` (Surface → Freeform). Wire
   the lines into Curve and the Pipe_Radius slider into Radius. A small Panel
   holding 1 feeds Caps, so both ends of every pipe are closed. The result is a
   row of round bars at even heights inside the frame.

## Settings

| Control | Saved value | What it changes |
| --- | --- | --- |
| Pipe_Count | 14 | Number of bars in each frame. |
| Offset | 1 | Spacing adjustment used alongside Pipe_Count. |
| Bar_Length | 44 (41.08 in the action view) | Length of each horizontal bar along Y. |
| Pipe_Radius | 1.0 | Radius of each round bar. |
| Panel into Caps | 1 | Caps the pipe ends. |

## Check your work

Wire a Panel into the Series output and count the values: it should match
Pipe_Count. The Points Panel should list the same number of points. Change
Pipe_Count to a smaller number and both lists shrink together. Set Bar_Length
to a much smaller value and the bars shorten while the spacing stays the same.

## Limits

- The bars are horizontal and run along world Y only. A frame rotated on plan
  needs its own direction vector.
- The definition reads a rectangular box, so the frame geometry needs to be
  axis-aligned for the X, Y and Z intervals to match its faces.
- Bar count is set directly by Pipe_Count and the spacing is worked out from
  it. There is no separate spacing slider.
- It builds bars only: no frame, fixings, brackets or vertical members.
- The geometry lives in Grasshopper until you bake it (right-click `Pipe`,
  choose Bake).

The steel frames belong to the measured first-floor townhouse in the
[As-Built Study](../../models/asbuilt-fstflr.html). A rendered still, both
definition images and a short animation are on the
[Parametric Studies page](../../computational.html#security-grilles).

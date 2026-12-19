# Privacy Screen

This definition turns a single rectangle into a perforated screen. It scatters
random points inside the rectangle, builds a Voronoi diagram from them, shrinks
each cell toward its own centre, and fills the band between the original and
shrunk outlines with a solid web. The result is a panel with an opening in
every cell, like a cellular screen.

File: `townhouse-voronoi-privacy-screen.gh`. Built in Rhino 8 (Grasshopper 1.0).

![Definition](townhouse-voronoi-privacy-screen-def.png)

## Before you start

Grasshopper is the visual-programming add-on that runs inside Rhino. You place
components (boxes that each do one job) on a canvas and connect their inputs
and outputs with wires, so data flows left to right. Number sliders hold the
values you can adjust, and a Panel wired to an output shows what that output
contains. Baking turns the preview into ordinary Rhino geometry.

Two terms come up a lot in this guide. A Voronoi diagram divides an area so
that each starting point owns the patch closer to it than to any other point;
the patches are the cells. A centroid is the balance point of a shape, which
this definition uses as the centre for shrinking each cell. Component ribbon
paths are written as `Vector → Grid`, meaning the Vector tab, then the Grid
panel.

## What it does

You give it one rectangle, the outline of the screen. It scatters 124 random
points inside, builds the Voronoi cells for those points clipped to the
rectangle, and shrinks each cell to 81% of its size about its own centroid.
The original cell and the shrunk cell become two outlines in one list, and a
surface is made between them. That surface is the web. Because every cell
shrinks toward its own middle, a large cell ends up with a thicker rim and a
small cell with a finer one, which is where the uneven, organic look comes
from. Finally the web is extruded 90 mm along the X axis to give it depth.

Four sliders control it: point count (124), random seed (16), shrink factor
(0.81) and thickness (90). The thickness is in millimetres, the unit of the
Rhino file.

## The chain in one picture

```text
Rectangle curve
  ├── Populate 2D (Count 124, Seed 16) ──► 124 random points
  │      └── Voronoi (boundary = rectangle) ──► 124 cells
  │            ├── Area ──► centroid of each cell
  │            └── Scale (factor 0.81, centre = centroid) ──► shrunk cells
  │                  └── Merge (cells + shrunk cells)
  │                        └── Boundary Surfaces ──► web surfaces
  │                              └── Extrude (Unit X × 90) ──► solid screen
  └── Boundary Surfaces ──► plain panel surface (preview only)
```

## Step by step

1. **Reference the rectangle.** Component: `Curve` parameter (Params →
   Geometry). Right-click, choose Set one Curve, and click the rectangle in
   Rhino. It is used three times: as the region for the points, as the boundary
   for the Voronoi cells, and as the outline of a plain panel surface.
2. **Scatter the points.** Component: `Populate 2D` (Vector → Grid). Wire the
   rectangle into Region, the Count slider (124) into Count and the Seed slider
   (16) into Seed. You get 124 random points inside the rectangle. The seed
   chooses which random layout you get: the same seed gives the same pattern,
   and a new seed gives a new pattern with the same number of points.
3. **Build the cells.** Component: `Voronoi` (Vector → Grid). Wire the points
   into Points and the rectangle into Boundary. Leave Radius and Plane empty.
   The output is one closed cell per point, 124 cells in all, cut off at the
   rectangle edge.
4. **Shrink each cell about its own middle.** Components: `Area` (Surface →
   Analysis) and `Scale` (Transform → Affine). Wire the cells into `Area` and
   take its Centroid output. Wire the cells into G (Geometry) of `Scale`, the
   centroids into C (Center) and the Factor slider (0.81) into F. Each cell
   shrinks to 81% of its size toward its own centre. The Area output itself is
   not used. Because every cell scales about its own centroid, large cells keep
   a thicker rim than small ones, which gives the pattern its organic look.
5. **Make the web.** Components: `Merge` (Sets → Tree) and `Boundary
   Surfaces` (Surface → Freeform). Merge the original cells (D1) and the shrunk
   cells (D2) into one list and wire it into Edges. Each shrunk cell sits inside
   its original cell, so the inner outline becomes a hole. The result is a
   ring-shaped surface for every cell: the band between the two outlines is the
   web, and the shrunk cell is the opening.
6. **Give it thickness.** Components: `Unit X` (Vector → Vector), `Amplitude`
   (Vector → Vector) and `Extrude` (Surface → Freeform). `Unit X` is a vector
   (a direction arrow) of length 1 along the world X axis. `Amplitude` sets its
   length to the thickness slider (90). `Extrude` pushes the web surfaces along
   that vector,
   so the screen is 90 mm thick. The direction is world X, which means the
   rectangle has to stand in the YZ plane for the extrusion to add thickness. A
   rectangle drawn in another plane needs a different direction vector.
7. **Send it to Rhino.** Component: `Context Bake`. It collects the extrusions
   so they land in Rhino when the file is run with the Grasshopper Player. In
   the normal editor you can ignore it and bake by right-clicking `Extrude` and
   choosing Bake.

## Settings

| Slider | Saved value | What it changes |
| --- | --- | --- |
| Count | 124 | Number of points, so the number of cells and openings. |
| Seed | 16 | Which random layout you get. Same seed, same pattern. |
| Factor (into Scale) | 0.81 | How much each cell shrinks. Lower means smaller openings and a thicker web. Keep it between 0 and 1. |
| Thickness (into Amplitude) | 90 mm | Depth of the extrusion. |

## Check your work

Plug a Panel into the `Voronoi` Cells output. It should list 124 cells. Change
the seed and the pattern changes but the count stays at 124. Set the factor to
0.5 and the openings visibly shrink.

## Limits

- The points are random, so some cells are small slivers and some are large.
  There is no minimum opening size, and nothing checks how solid the web is.
- Cells at the edge are cut off by the rectangle, so the openings there are
  partial.
- There is no frame in this definition; the screen is the web only.
- It is a geometry study. Daylight, privacy angles and fixing are not
  evaluated.

A rendered view, both definition images and a short animation are on the
[Parametric Studies page](../../computational.html#townhouse-voronoi-privacy-screen).

# Security Grilles

Grasshopper definition for the security grilles built alongside the As-Built Study.

File: `security-grilles.gh`.

The steel frame was modelled in Rhino. The Grasshopper definition builds the repeating cylindrical bar pattern inside that frame. Security grilles were installed at the windows of the measured first-floor townhouse.

## Step by step

1. The steel frame is modelled in Rhino.
2. The frame edges are used as the boundary for the bar layout.
3. The Grasshopper definition places repeating cylindrical bars inside that frame.
4. Bar spacing and radius are set in the definition; changing either rebuilds the layout.
5. The baked bars sit inside the steel frame, matching the security grilles installed at the windows.

A rendered still, both definition images and a short animation are on the [Parametric Studies page](../../computational.html#security-grilles).

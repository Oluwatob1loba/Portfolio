# Limitations

Read this before using the output for a real project.

## The kit is not

- a land survey;
- a title or boundary certification;
- a statutory planning approval;
- a flood, drainage or geotechnical report;
- a structural design;
- a finished architectural proposal.

## Evidence rules

- Only measured inputs supplied by the user are treated as measured.
- Derived layers are labelled as derived.
- Unmeasured field evidence stays written as a survey gap.
- No setback, floor level, flood level, water-table reading, tree girth or neighbouring storey count is invented.

## Terrain and climate

- Supplied 3D contours are used when present.
- If no contour DXF is supplied, contours can be extracted from a DEM over a configurable box around the site.
- If neither is supplied, the sheets say `GROUND LEVELS NOT SUPPLIED`.
- Hillshades and flow accumulation are indicative only. They are not plot-scale shadow or flood studies.
- Wind comes from an hourly archive or a supplied file. It is not an on-site anemometer record.

## Diagnostics and atlas

- Solar geometry uses the NOAA sun-position algorithm and clear-sky direct beam only. It ignores clouds, diffuse sky radiation, albedo and vegetation.
- Building heights are not surveyed. The primary scenario (default 6 m) and the 3/6/9 m sweep are assumptions, labelled on every relevant page.
- Horizon and viewshed use a 1 m surface raster of terrain plus building blocks. They do not model vegetation, moving objects or facade-level detail.
- Terrain derivatives describe the DEM cell scale. When the DEM cell is larger than the plot, no plot-scale slope, ponding or shadow claim is made from the DEM.
- Shadow snapshots use flat-ground projection, not terrain relief.
- Wind is an hourly reanalysis archive, not an on-site anemometer record.
- Monte Carlo intervals show sensitivity to stated error assumptions; they are not statistical confidence intervals about the site.

## Design suggestions

- Design moves come from a growing general heuristics library.
- Numeric triggers are screening thresholds, not legal standards.
- The regulatory rulebook is empty until a reviewed corpus is supplied.
- A rule is a prompt for discussion, not a substitute for design judgement.

## Publication

- The public example is sanitised: the case-study name, location and coordinate displays are withheld.
- The measured plot shape still comes from a real example. Do not publish source geometry or a client's site without permission.
- Use the display override fields in `project` for any public copy.

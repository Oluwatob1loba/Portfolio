# Limitations

Read this before using the output for a real project. The kit is built to make
its gaps visible, and this document lists them in one place so nobody has to
work them out from the sheets. Knowing what a tool cannot do is part of using
it well.

## What the kit is not

The output is a preliminary assessment for an early design conversation. It is
not any of the following:

- **A land survey.** Boundaries and levels come from what you supply. Nothing
  is measured by the kit itself.
- **A title or boundary certification.** The boundary is drawn from your
  vertices or DXF and does not prove ownership or legal extent.
- **A statutory planning approval.** No rule in the kit is a planning
  condition. The regulatory rulebook stays empty until a reviewed corpus
  exists.
- **A flood, drainage or geotechnical report.** Drainage lines and flow paths
  are terrain indicators, not engineering studies.
- **A structural design.** No member sizing, load path or stability check is
  performed.
- **A finished architectural proposal.** The sheets frame the site and prompt
  design responses; they do not decide the design.

## Evidence rules

The kit follows a simple rule: a value is only as strong as where it came
from.

- Only measured inputs supplied by the user are treated as measured.
- Derived layers are labelled as derived, with the method that produced them.
- Unmeasured field evidence stays written as a survey gap. A gap is a result,
  not a failure.
- No setback, floor level, flood level, water-table reading, tree girth or
  neighbouring storey count is invented to fill a blank.
- The low-input tier is labelled unverified and approximate on every sheet,
  even though it produces the same drawings as the measured tier.

## Terrain and ground levels

- Supplied 3D contours are used when present.
- If no contour DXF is supplied, contours can be extracted from a DEM over a
  configurable box around the site.
- If neither is supplied, the sheets state `GROUND LEVELS NOT SUPPLIED` and
  no elevation is guessed.
- Hillshades and flow accumulation are indicative only. They are not
  plot-scale shadow or flood studies.
- Terrain derivatives describe the DEM cell scale. When the DEM cell is larger
  than the plot, no plot-scale slope, ponding or shadow claim is made from the
  DEM.
- Wind comes from an hourly archive or a supplied file. It is not an on-site
  anemometer record.

## Diagnostics and the atlas

- **Solar geometry** uses the NOAA sun-position algorithm and clear-sky direct
  beam only. It ignores clouds, diffuse sky radiation, albedo and vegetation,
  so it shows the geometry of sun and shadow, not an energy yield.
- **Building heights are not surveyed.** The primary scenario (default 6 m) and
  the 3 m, 6 m and 9 m sweep are assumptions, labelled on every relevant page.
  The sweep is there to show how much the findings move when the assumption
  changes.
- **Horizon and viewshed** use a 1 m surface raster of terrain plus building
  blocks. They do not model vegetation, moving objects or facade-level detail.
- **Shadow snapshots** use flat-ground projection, not terrain relief.
- **Wind** is an hourly reanalysis archive (a modelled record built from
  observations, not a direct measurement at the site), not an on-site
  anemometer record.
- **Uncertainty intervals** come from Monte Carlo runs (repeating a calculation
  with randomly varied inputs). They show sensitivity to the stated error
  assumptions; they are not statistical confidence intervals about the site.
- **Missing inputs stay missing.** Where a DEM or context layer is absent, the
  relevant atlas page is an explicit gap rather than an estimate.

## Design suggestions

- Design moves come from a growing general heuristics library (rules of thumb
  for discussion), not from a fixed checklist.
- Numeric triggers are screening thresholds, not legal standards.
- The regulatory rulebook is empty until a reviewed corpus is supplied.
- A rule is a prompt for discussion, not a substitute for design judgement.
- The library can only evaluate metrics the kit actually computes. Entries
  marked `needs_metric` are recorded ideas waiting for that support.

## Publication and privacy

- The public example is sanitised: the case-study name, location and
  coordinate displays are withheld.
- The measured plot shape still comes from a real example. Do not publish
  source geometry or a client's site without permission.
- Use the display override fields in `project` for any public copy, and follow
  `docs/NAMING_AND_DISCLOSURE.md`.
- Source data such as the Open Buildings cell and raw wind archives are not
  committed to the repository.

## The QGIS plugin

- The plugin is a guided front end that collects inputs, checks them and writes
  `site.yml`. It is not a replacement for the portable engine.
- The in-session run path exists in code but has not been verified in a real
  QGIS profile. Until it is, the supported route is to write the config in the
  panel and run the kit with `run.bat`.
- The plugin carries no statutory numbers and does not perform the assessment
  itself.

## How to use the outputs responsibly

Treat every sheet as a record of evidence and assumptions, not as a certificate.
Read the basis of assessment sheet alongside any drawing, check the evidence
grade on each finding, and replace a scenario or gap with measured data before
the design moves past an early conversation.

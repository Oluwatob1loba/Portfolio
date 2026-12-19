# Naming and disclosure

The kit was developed on a real residential site. The private analysis
documents can keep the original project name, but anything copied into the
portfolio, plugin examples, social posts or public documentation must use
neutral labels. This note explains which labels to use, how the display
overrides work and what must stay out of the repository.

## Why display overrides exist

The measured geometry and the analysis have to stay real: an example with a
made-up plot shape would not show how the kit behaves. Location and identity
are different. They are replaced at the display layer only, so the drawings
still quote the real measurements while the names, coordinates and grid
references on the page are neutral.

The override fields are display-only. They do not change the measured geometry,
the metrics or the findings.

## Public labels

Use these labels in public copies:

| Field | Public label |
| --- | --- |
| Project name | `EXAMPLE RESIDENTIAL SITE` |
| Location line | `LOCATION WITHHELD` |
| Anchor display | `COORDINATE WITHHELD` |
| Wind-grid display | `GRID POINT WITHHELD` |
| Drawing prefix | `PSA` |
| Boundary source note | `MEASURED BOUNDARY DXF` |
| Contour source note | `SUPPLIED 3D CONTOURS` |

The low-input example uses slightly different labels to match its evidence
tier: `APPROXIMATE MAP POINT`, `APPROXIMATE MAP GRID`,
`MAP TRACE / TAPE - UNVERIFIED` and `GROUND LEVELS NOT SUPPLIED`.

## Display override fields

Set the overrides in the `project` section of the configuration file:

```yaml
project:
  anchor_display: "COORDINATE WITHHELD"
  wind_grid_display: "GRID POINT WITHHELD"
  site_line: "SITE     LOCATION WITHHELD"
  boundary_source_display: "MEASURED BOUNDARY DXF"
  contour_source_display: "SUPPLIED 3D CONTOURS"
```

Leave them `null` for a live project where the real labels are intended. The
worked public example sets them to the neutral labels above; the low-input
example sets the approximate versions.

## What not to publish

- The original case-study name.
- Source DXF files from a client project.
- The Open Buildings cell (a large downloaded data tile).
- Raw wind archives with client-identifying names.
- Working scripts containing absolute source paths.
- `site.yml` containing local absolute paths.
- `PORTFOLIO.md`.

## Check before release

Before releasing an example or a new sheet, run a text search across the output
and the repository for the original case-study name, its location and its known
coordinate values. Those words are deliberately not written in this public
document, so the search list has to come from the private notes.

Only neutral labels such as `EXAMPLE-SITE` should appear in the public files.
If any private name, location or coordinate turns up, regenerate the example
with the display overrides in the private `site.public.yml` and check again.

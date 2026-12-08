# Naming and disclosure

The main analysis documents may keep the original project name. Anything copied into the portfolio, plugin examples, social posts or public documentation must use neutral labels.

## Public labels

Use:

- `EXAMPLE RESIDENTIAL SITE` for the project name;
- `LOCATION WITHHELD` for the location line;
- `COORDINATE WITHHELD` for the anchor display;
- `GRID POINT WITHHELD` for the wind-grid display;
- `PSA` as the drawing prefix;
- `MEASURED BOUNDARY DXF` and `SUPPLIED 3D CONTOURS` for source notes.

## Display override fields

These are display-only. They do not change the measured geometry or the analysis:

```yaml
project:
  anchor_display: "COORDINATE WITHHELD"
  wind_grid_display: "GRID POINT WITHHELD"
  site_line: "SITE     LOCATION WITHHELD"
  boundary_source_display: "MEASURED BOUNDARY DXF"
  contour_source_display: "SUPPLIED 3D CONTOURS"
```

Leave them `null` for a live project where the real labels are intended.

## Do not publish

- the original case-study name;
- source DXF files from a client project;
- the Open Buildings cell;
- raw wind archives with client-identifying names;
- working scripts containing absolute source paths;
- `site.yml` with local absolute paths;
- `PORTFOLIO.md`.

## Check before release

Before release, run a text search for the original case-study name, its location and its known coordinate values. Those words are deliberately not written in this public document.

Only neutral labels such as `EXAMPLE-SITE` should appear. If any private name, location or coordinate appears, regenerate the example with the display overrides in the private `site.public.yml`.

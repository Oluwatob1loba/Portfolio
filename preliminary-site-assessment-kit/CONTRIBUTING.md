# Contributing

Contributions are welcome, especially to the design heuristics library and to the guided QGIS workflow.

## Good first contributions

- Add a sourced heuristic to `rules/heuristics_library.yml`.
- Promote a `needs_metric` entry into `rules/general.yml` once the metric exists.
- Improve a plain-language label in `qgis_plugin/site_assessment/core/fields.py`.
- Add a test for validation or config writing.
- Improve `LIMITATIONS.md` so the tool says clearly what it cannot do.

## Adding a heuristic

Every active rule should have:

- `id`, `kind`, `priority`
- `category`
- `source_type` and `reference`
- `confidence`
- `when` conditions using metrics that actually exist
- `finding`, `evidence`, `response` and `verify`

If the rule needs a metric the kit does not yet compute, add it to `rules/heuristics_library.yml` as `needs_metric` instead of guessing.

## Rules to keep

- No statutory number without a reviewed, named instrument.
- No measured value invented from a brief or from memory.
- No client name, coordinate or geometry in public examples without permission.
- Use display overrides for public copies: `anchor_display`, `wind_grid_display`, `site_line`, `boundary_source_display` and `contour_source_display`.
- Keep the regulatory rulebook empty until a reviewed corpus exists.

## Tests

```bat
cd qgis_plugin
"C:\OSGeo4W\bin\python.exe" -m unittest discover -s tests -v
```

For a full worked run, copy `site.example.yml` to `site.yml`, substitute measured paths in `inputs/README.md`, then run `run.bat`.

## Pull request checklist

- [ ] Plain-language description of the change
- [ ] Source or rationale for any new heuristic
- [ ] No new statutory claim
- [ ] No client-identifying data
- [ ] Tests pass
- [ ] Example outputs regenerated if board wording changed

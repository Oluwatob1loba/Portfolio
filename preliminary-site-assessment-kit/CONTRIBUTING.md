# Contributing

Contributions are welcome, especially to the design heuristics library, the
plain-language labels in the QGIS panel, and the limitations document. The kit
is deliberately conservative about evidence, so the contribution rules below
exist to keep that promise intact.

## Good first contributions

- Add a sourced heuristic to `rules/heuristics_library.yml`.
- Promote a `needs_metric` entry into `rules/general.yml` once the metric
  exists and is tested.
- Improve a plain-language label in
  `qgis_plugin/site_assessment/core/fields.py`.
- Add a test for validation, config writing or log streaming.
- Improve `LIMITATIONS.md` so the tool states clearly what it cannot do.
- Fix wording in the sheets or docs that is unclear to someone new to site
  assessment.

## Understanding a rule

A rule lives in a YAML list (a plain-text list of key and value entries). Each
active rule carries:

| Field | What it means |
| --- | --- |
| `id` | Short stable identifier, for example `G01` for general heuristics or `L01` for local regulatory rules |
| `kind` | `constraint` or `opportunity` |
| `priority` | Ordering weight when several rules match |
| `category` | Topic group, such as compact planning or water and maintenance |
| `source` and `reference` | Where the rule comes from, named specifically enough to check |
| `confidence` | How settled the source is, for example `established` |
| `status` | `active`, `needs_metric` or `research_candidate` |
| `when` | The condition that triggers the rule, written against metrics that exist |
| `finding` | What the sheet reports, with placeholders filled from the metrics |
| `evidence` | Where the measured or derived value came from |
| `response` | The design prompt the rule raises |
| `verify` | What a person should check on site or in a later stage |

## Adding a heuristic

1. Write the idea in `rules/heuristics_library.yml` first. If the kit cannot
   compute the number it needs yet, mark it `needs_metric` instead of guessing.
2. Once the metric exists, add an active rule to `rules/general.yml` with the
   fields above.
3. Use metrics that the engine actually computes. A condition on a metric that
   does not exist will never fire.
4. Cite a real source in `reference`. "Common practice" is not a reference.
5. Run the kit on the worked example and check the new finding, evidence and
   response on the sheets.

Example of the shape of an active rule:

```yaml
- id: G99
  kind: constraint
  priority: 80
  category: access_and_movement
  source: general_design_heuristics
  reference: "Name of the source document or guidance"
  confidence: established
  status: active
  when:
    all:
      - {metric: frontage_m, op: "<", value: 10}
  finding: "Measured frontage is {frontage_m:.2f} m."
  evidence: "Measured boundary layer {boundary_layer}."
  response: "Keep the entry and service core on one edge."
  verify: ["Confirm access width on site."]
```

Rules for statutory numbers live in `rules/local_regulatory.yml` and only
after a named instrument has been reviewed. That file is empty by default and
should stay that way until then.

## Adding a computed metric

Metrics are collected in `engine.py` under `collect_metrics`. A new metric
needs a test that proves the value on a known input. Once it is collected, any
`needs_metric` catalogue entry that depends on it can be promoted into
`rules/general.yml`.

## Improving the QGIS panel

- Keep QGIS imports inside `mainPlugin.py` and `ui/`.
- Keep validation and config writing in pure Python under `core/`, so they can
  be tested outside QGIS.
- Use plain-language labels and help text. A new field needs a label, a short
  explanation and validation.
- Do not add statutory numbers or client data to the interface.

## Rules to keep

- No statutory number without a reviewed, named instrument.
- No measured value invented from a brief or from memory.
- No client name, coordinate or geometry in public examples without permission.
- Use the display overrides for public copies: `anchor_display`,
  `wind_grid_display`, `site_line`, `boundary_source_display` and
  `contour_source_display`.
- Keep the regulatory rulebook empty until a reviewed corpus exists.
- Keep `LIMITATIONS.md` honest when a new feature adds a new assumption.

## Tests

The analytical routines and plugin tests need the OSGeo4W Python that ships
with QGIS (it provides numpy, scipy and the geospatial libraries). From the kit
folder:

```bat
C:\OSGeo4W\bin\python-qgis.bat -m unittest tests.test_geo_core
```

From the `qgis_plugin` folder:

```bat
C:\OSGeo4W\bin\python-qgis.bat -m unittest discover -s tests -v
```

The first command runs the 19 synthetic tests for the geospatial routines. The
second runs the 8 plugin tests for config writing, engine discovery and log
streaming.

For a full worked run, copy `site.example.yml` to `site.yml`, put the source
files in `inputs/` as described in `inputs/README.md`, then run `run.bat`.

## Pull request checklist

- [ ] Plain-language description of the change
- [ ] Source or rationale for any new heuristic
- [ ] No new statutory claim
- [ ] No client-identifying data
- [ ] Tests pass
- [ ] Example outputs regenerated if sheet wording or visuals changed
- [ ] `LIMITATIONS.md` updated if the change adds a new assumption or limit

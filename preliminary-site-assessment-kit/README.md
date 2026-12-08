# Preliminary Site Assessment Kit

A client-facing starter kit for turning a small set of **measured** site inputs into a board-ready preliminary assessment. It is designed for a designer or an informed client to adapt on their own laptop. The workflow can be followed by hand, through the guided QGIS panel, or with an AI assistant. Measured inputs stay separate from derived work and survey gaps.

This is not a survey, not a statutory approval and not a finished design proposal. It produces a defensible first conversation set.

## Why it exists

Clients can often describe a preferred look before they can say what they need to know about the site. The kit makes the second conversation possible. It turns measured inputs into questions about access, orientation, terrain, context and evidence, before a design direction is fixed. It does not address aesthetics and does not decide the design.

## What is in this folder

- `engine.py`, `run.py`, `run.bat` — the portable batch pipeline.
- `templates/` — tokenised QGIS and PDF build scripts.
- `rules/general.yml` — evaluated design moves.
- `rules/heuristics_library.yml` — a growing catalogue of architectural rules of thumb.
- `rules/local_regulatory.yml` — an empty slot for a reviewed local corpus. No statutory rule is guessed.
- `qgis_plugin/site_assessment/` — a QGIS plugin with a guided input panel and in-session engine run.
- `example_output.pdf` and `example_contact_sheet.png` — a sanitised 12-sheet worked example.
- `docs/` — architecture, limitations, naming rules and thread roadmap.

Source data is not included. See `inputs/README.md` for the file names the kit expects.

## Quick start

1. Copy this folder into your project area.
2. Put your measured DXF, Open Buildings cell and optional terrain inputs in `inputs/`.
3. Copy `site.template.yml` to `site.yml` and fill it in with the user's measured values. An assistant can do the typing, but the user confirms every value.
4. Run `run.bat`.
5. Open the generated PDFs and QGIS project from `outputs.root`.

The QGIS plugin is an alternative to hand-editing `site.yml`. It collects inputs, checks them, writes the config, runs the portable engine in the current QGIS session and streams the log into the panel.

## Design suggestions

The kit does not select from a fixed list of thirteen rules. It draws from a **growing general design heuristics library**:

- `rules/general.yml` holds 41 active, evaluated rules.
- `rules/heuristics_library.yml` holds a 56-entry catalogue across ten categories.
- Entries are marked as `active`, `needs_metric` or `research_candidate`, so the library can grow as new metrics and sources are added.
- Numeric triggers are screening thresholds, not legal standards.

Contributions to the library are welcome. See `CONTRIBUTING.md`.

## Public naming

The worked example uses neutral labels, withheld location text and display overrides for coordinates and wind-grid references. The original case-study name stays in the private analysis documents only. See `docs/NAMING_AND_DISCLOSURE.md`.

## Licence

MIT. See `LICENSE`. The checked `Portfolio` repository has no root licence file, so this folder keeps its own MIT `LICENSE`. If that changes, follow the repository root licence and do not add a second root licence without agreement.

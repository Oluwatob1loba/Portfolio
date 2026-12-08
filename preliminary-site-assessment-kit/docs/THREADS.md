# Threads

This kit is the first thread in a wider portfolio of computational design and urban analysis work. Each thread keeps the same simple structure:

```text
thread/
  README.md          plain-language purpose
  LIMITATIONS.md     what it cannot do
  ROADMAP.md         phases
  CONTRIBUTING.md    how others can add tools
  examples/          sanitised public outputs
  tests/             reproducible checks
```

## Thread 01 — Preliminary site assessment

Status: baseline ready, scaffolded for guided use.

Question: can a small measured input set produce a traceable preliminary assessment before design starts?

Current method: YAML config, portable batch engine, rule-based design responses and A2 board sheets.

## Thread 02 — General design heuristics library

Status: growing.

Question: what reusable, sourced architectural rules of thumb can help a designer and a client discuss a site without inventing evidence?

Current method: active evaluated rules plus a catalogue marked `needs_metric` and `research_candidate`.

## Thread 03 — Guided QGIS workflow

Status: Phase 2 implemented, pending GUI hand-off in a real QGIS profile.

Question: can a non-technical user collect the right inputs inside QGIS instead of editing YAML?

Current method: dock panel, plain-language validation and config writer.

## Future threads

- Local climate and comfort screening.
- Urban context and massing studies.
- Public-realm and pedestrian movement checks.
- Reviewed local regulatory corpus, only when sources exist.

Each future thread should reuse the same evidence rule: measured inputs stay measured, derived work stays labelled, and gaps stay visible.

# Research threads

The site assessment kit is the first thread in a wider body of computational
design and urban analysis work. A thread is a line of work with its own
question, evidence rules and public outputs. Keeping them separate makes each
one easier to test and easier to explain.

Each thread is meant to follow the same simple shape:

```text
thread/
  README.md          plain-language purpose
  LIMITATIONS.md     what it cannot do
  ROADMAP.md         phases
  CONTRIBUTING.md    how others can add tools
  examples/          sanitised public outputs
  tests/             reproducible checks
```

## Thread 01: Preliminary site assessment

**Status:** baseline ready, scaffolded for guided use.

**Question:** can a small measured input set produce a traceable preliminary
assessment before design starts?

**Current method:** one YAML configuration file (plain-text settings), a
portable batch engine, rule-based design responses, twelve A2 board sheets and
a seven-page geospatial diagnostics atlas.

This is the thread in `preliminary-site-assessment-kit/`. It has two evidence
tiers (measured and low-input), an empty regulatory rulebook by design, and a
QGIS plugin scaffold that collects inputs and writes the configuration.

## Thread 02: General design heuristics library

**Status:** growing.

**Question:** what reusable, sourced architectural rules of thumb can help a
designer and a user discuss a site without inventing evidence?

**Current method:** active evaluated rules in `rules/general.yml` (41 at
present) plus a catalogue in `rules/heuristics_library.yml` (56 entries across
ten categories) marked `needs_metric` or `research_candidate` where the kit
cannot compute the required value yet.

Each entry names its source, a reference and a confidence note, so a rule can
be checked rather than taken on trust. The library grows by promoting entries
into active rules once their metric exists.

## Thread 03: Guided QGIS workflow

**Status:** Phase 1 scaffold.

**Question:** can a non-technical user collect the right inputs inside QGIS
instead of editing YAML by hand?

**Current method:** a dock panel, plain-language validation and a configuration
writer that produces `site.yml` for the portable kit. The in-session run path
is scaffolded in code but has not been verified in a real QGIS profile, so the
supported route is to write the configuration in the panel and run the kit with
`run.bat`.

## Future threads

These are directions rather than commitments:

- Local climate and comfort screening.
- Urban context and massing studies.
- Public-realm and pedestrian movement checks.
- A reviewed local regulatory corpus, only when named sources exist.

## The shared evidence rule

Every thread keeps the same rule: measured inputs stay measured, derived work
stays labelled as derived, and gaps stay visible. A thread can add new methods,
but it cannot quietly turn an assumption into a measurement.

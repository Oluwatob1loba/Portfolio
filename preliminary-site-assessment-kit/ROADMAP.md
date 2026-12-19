# Roadmap

The kit grew in stages, and the order matters: evidence and drawings came
first, then a guided way to collect inputs, then richer measurements. Each phase
below says what it adds, why it comes at that point and where it stands now.

Current position: Phase 0 and Phase 1 are done, Phase 2 is scaffolded but not
yet verified in a real QGIS profile, and Phases 3 to 6 are planned.

## Phase 0: baseline (done)

The starting point was a single configuration file and a portable pipeline that
could produce a complete set of drawings without depending on one machine.

- One YAML input surface (a plain-text configuration file).
- Portable batch engine with DXF, DEM and no-level contour modes.
- Twelve A2 preliminary sheets with selectable text.
- Growing heuristic library: 41 active rules and 56 catalogue entries.
- Sanitised public example and contact sheet.

This phase set the evidence rules the later phases inherit: measured inputs
stay measured, derived work is labelled, and gaps stay visible.

## Phase 1: guided QGIS setup (done in the scaffold)

Hand-editing YAML is fine for the author and a barrier for everyone else. Phase
1 adds a thin front end inside QGIS (the open-source desktop GIS) that asks for
the inputs in plain language and writes the same configuration file.

- Plugin opens from the QGIS Vector menu.
- Plain-language input panel.
- Required-file and number checks.
- Writes `site.yml` for the portable kit.
- Display overrides for public drawings.

Status: complete in the scaffold and covered by unit tests. The supported route
today is to collect inputs in the panel, write `site.yml` and run `run.bat`.

## Phase 2: in-QGIS execution (scaffolded, not verified)

Once the config can be written inside QGIS, the next step is to run the engine
from the same panel so the user never has to leave QGIS.

- Run the portable engine from the plugin without hand-editing YAML.
- Stream the engine log into the QGIS panel.
- Open the generated PDF and QGIS project when finished.
- Preserve the one-process QGIS workaround documented in the architecture note.

Status: scaffolded in code, not yet verified in a real QGIS profile. The
generated QGIS build uses a local `QgsProject()` so a run does not clear the
active project, and the engine runs in the current interpreter because spawning
a second process or a second `QgsApplication` broke Qt on the Windows OSGeo4W
build. The remaining step is a GUI click-through in a real QGIS profile. Until
that is done, treat this phase as unfinished.

## Phase 3: richer metrics

The rule library already contains entries marked `needs_metric` because the kit
does not yet compute the value they need. This phase fills those gaps.

- Add room depth, window head height, glazing ratio and neighbouring storeys
  as optional inputs.
- Promote `needs_metric` catalogue entries into active rules once their metric
  exists.
- Expand the categories that can be evaluated on a small residential plot.

The order is deliberate: a rule should not become active until the metric it
depends on is computed and tested, otherwise the library fills with prompts the
engine can never trigger.

## Phase 4: Processing provider

QGIS has a Processing framework that lets tools be chained with others. Wrapping
the lightweight checks as Processing algorithms lets users plug the kit into
their own models.

- Expose lightweight checks as QGIS Processing algorithms.
- Allow users to chain the kit into their own models.
- Keep the full board set as a separate output step.

## Phase 5: optional reviewed regulatory corpus

The regulatory rulebook (`rules/local_regulatory.yml`) is empty by design.
This phase can add rules only when a named instrument has actually been read
and reviewed.

- Only add rules that cite a named instrument and a review date.
- Keep statutory rules separate from general heuristics.
- Never infer a setback, flood level or approval condition.

## Phase 6: translations and wider adoption

- Translate the plugin panel and help.
- Publish to the QGIS plugin repository once metadata and licence are final.
- Accept community tools under the same evidence and naming rules.

## What stays fixed

Whatever phase is next, a few rules do not change: no invented measurements,
no statutory numbers without a reviewed source, no client-identifying data in
public examples, and gaps shown as gaps. Those constraints are what make the
outputs usable in a first conversation.

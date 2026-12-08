# Roadmap

## Phase 0 — baseline (done)

- One YAML input surface.
- Portable batch engine with DXF, DEM and no-level contour modes.
- 12 A2 preliminary sheets with selectable text.
- Growing heuristic library: 41 active rules and 56 catalogue entries.
- Sanitised public example and contact sheet.

## Phase 1 — guided QGIS setup (current scaffold)

- Plugin opens from the QGIS Vector menu.
- Plain-language input panel.
- Required-file and number checks.
- Writes `site.yml` for the portable kit.
- Display overrides for public drawings.

Status: complete in the scaffold and unit-tested.

## Phase 2 — in-QGIS execution

- Run the portable engine from the plugin without hand-editing YAML.
- Stream the engine log into the QGIS panel.
- Open the generated PDF and QGIS project when finished.
- Preserve the one-process QGIS workaround documented in the architecture note.

Status: implemented. The generated QGIS build uses a local `QgsProject()`, so a run does not clear the active project. Unit tests, a full batch run and a headless QGIS import from the installed profile pass. The GUI click-through in a real QGIS profile is the remaining hand-off step.

## Phase 3 — richer metrics

- Add room depth, window head height, glazing ratio and neighbouring storeys as optional inputs.
- Promote `needs_metric` catalogue entries into active rules.
- Expand the categories that can be evaluated on a small residential plot.

## Phase 4 — Processing provider

- Expose lightweight checks as QGIS Processing algorithms.
- Allow users to chain the kit into their own models.
- Keep the full board set as a separate output step.

## Phase 5 — optional reviewed regulatory corpus

- Only add rules that cite a named instrument and a review date.
- Keep statutory rules separate from general heuristics.
- Never infer a setback, flood level or approval condition.

## Phase 6 — translations and wider adoption

- Translate the plugin panel and help.
- Publish to the QGIS plugin repository once metadata and licence are final.
- Accept community tools under the same evidence and naming rules.

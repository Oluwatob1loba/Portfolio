# Changelog

## 0.2.0

- Enabled in-QGIS execution from the plugin. The portable engine runs in the current interpreter and streams its log into the panel.
- Added a local `QgsProject()` to the generated QGIS build so a plugin run does not clear the user's active project.
- Added engine-location discovery through `PSA_ENGINE_ROOT` for installs outside the portable kit folder.
- Added unit tests for log streaming and engine-location discovery.
- Filled Plugin Manager metadata with the `Oluwatob1loba` GitHub identity and maintainer email.

## 0.1.0

- Added a QGIS plugin scaffold with a guided input panel, validation and `site.yml` writer.
- Added display-only overrides for public copies: anchor, wind grid, site line, boundary source and contour source.
- Regenerated the public example with neutral labels and withheld location/coordinate displays.
- Added MIT licence, contribution guide, limitations, roadmap, architecture, naming and thread documents.
- Kept the regulatory rulebook empty by design.

## 0.0.1

- Baseline portable assessment kit: one YAML input surface, contour modes, heuristic library and 12 A2 preliminary sheets.

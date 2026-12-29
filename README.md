# Portfolio

This repository holds the source for my design portfolio at
[oluwatob1loba.github.io/Portfolio](https://oluwatob1loba.github.io/Portfolio/)
and the working material behind it: Rhino models, CAD drawings, Grasshopper
definitions, a layer standard and a worked site assessment example with an early kit.

The public site is a set of static pages. The documentation in the folders
below explains how the work was made, what each file does and where its limits
are, so that someone opening the repository can follow the reasoning without
having to guess.

## What is in the repository

| Area | Where | What it covers |
| --- | --- | --- |
| Website | `index.html`, `computational.html`, `preliminary-site-assessment-kit.html`, `models/*.html`, `404.html` | The public pages, shared stylesheet and scripts |
| 3D models and drawings | `models/villa-savoye/`, `models/townhouse/`, `models/floor-plan/`, `models/asbuilt-fstflr/` | Rhino models, base CAD files, gallery images |
| Parametric studies | `definitions/`, `assets/computational/` | Five Grasshopper definitions with their guides, action media and posters |
| Layer standard and level tagging | `models/layer-standard/` | Gallery images and three downloadable macros for Rhino and FreeCAD |
| Preliminary site assessment kit | `preliminary-site-assessment-kit/` | Worked 12-page example book, and the early kit that made it: engine, rules, settings files and tests |
| Site assets | `assets/` | Preview images and media used by the pages |

## Documentation map

| Document | What it covers |
| --- | --- |
| `definitions/README.md` | Index to the five Grasshopper definitions and the shared way their guides are written |
| `definitions/*/README.md` | Step-by-step rebuild guides: what each definition does, the logic chain, settings, checkpoints and limits |
| `models/layer-standard/scripts/README.md` | The Rhino and FreeCAD macros: what the layer table encodes, how to run the tools, how to extend them |
| `preliminary-site-assessment-kit/README.md` | What the kit makes, what works today, what is still early, and how to run it |
| `preliminary-site-assessment-kit/CHANGELOG.md` | Version history |

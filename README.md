# Portfolio

This repository holds the source for my architecture portfolio at
[oluwatob1loba.github.io/Portfolio](https://oluwatob1loba.github.io/Portfolio/)
and the working material behind it: Rhino models, CAD drawings, Grasshopper
definitions, a layer standard and a preliminary site assessment kit.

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
| Preliminary site assessment kit | `preliminary-site-assessment-kit/` | Portable assessment engine, templates, rules, example outputs, tests and QGIS plugin scaffold |
| Site assets | `assets/` | Preview images and media used by the pages |

## How the site is built

There is no build step and no framework. Each page is a standalone HTML file
that links the shared `styles-v34.css`, `site.js` and, on article pages,
`lightbox.js`. GitHub Pages serves the files exactly as they sit in the
repository.

Every content page follows the same skeleton: a hero band, a short introduction,
a facts row, figures with captions, and a project rail at the end with previous,
index and next links. Subpages use a text-only dark hero band so the page opens
on the title and the writing; the homepage keeps its full-width hero image.

Two scripts carry the interactive parts:

- `site.js` handles the sticky navigation, scroll progress, reveal animations,
  the cursor preview on work rows, the phone menu and the sheet reader on the
  site assessment page. The reader has twelve A2 sheet buttons and seven A3
  diagnostics buttons that switch one embedded PDF frame between
  a revised public example (previous example files withdrawn).
- `lightbox.js` opens any figure at full size. Click to open, use `+`, `-` or
  the mouse wheel to zoom, drag to pan, the arrow keys to move between images,
  `0` to fit and Escape to close. Where a vector source exists, a `Sharp PDF`
  button opens the matching PDF page, because enlarging a raster image cannot
  add detail that was never there. Figures keep direct links as a fallback when
  JavaScript is off.

## Run and preview locally

Open `index.html` in a browser, or serve the folder locally:

```bash
python -m http.server 8765
```

Then visit `http://127.0.0.1:8765/`. A local server behaves closer to GitHub
Pages than opening a `file://` path, especially for the embedded PDF reader.

One caching detail is worth knowing: browsers opening local files ignore cache
query strings such as `?v=2`, so a stylesheet change gets a new filename
(`styles-v34.css` and so on) instead of a version suffix.

## Editing the site

### Page conventions

- File names are lowercase and hyphenated, and gallery images live under
  `<page>/gallery/` or `<page>/`.
- Every image carries a real `alt` description plus its intrinsic `width` and
  `height`. The dimensions matter: the shared CSS lets images shrink cleanly on
  phones and prevents the layout jumping while a page loads.
- Side-by-side rows use `.row-2` or `.row-3` with a shared `--ar` aspect ratio
  set from the left image. Renders use the default crop; drawings, plans and
  screenshots add `.fit-contain` so nothing is cut off.
- Every video has `controls` and a `poster` frame. Videos are encoded with
  ffmpeg at a maximum width of 1280 px in H.264 at CRF 28 (H.264 is a common
  video format; CRF is its quality setting, where a lower number means higher
  quality), with faststart (which moves the index to the start of the file so
  playback can begin before the whole file arrives) and no audio.
- Every content page has a canonical URL (the preferred address for search
  engines), Open Graph tags (the title, description and image used when a page
  is shared on social media) and a sitemap entry in `sitemap.xml`. The 404 page
  is marked `noindex` and stays out of the sitemap. A new page also joins the
  previous and next links in the project rails of its neighbours.

### Copy and content rules

- Public copy is plain and specific. It does not invent numbers, client names,
  locations or claims that the files cannot support.
- Measured values stay measured, derived values stay labelled as derived, and a
  missing value is shown as a gap rather than filled in.
- The example site keeps neutral labels: `EXAMPLE RESIDENTIAL SITE`,
  `LOCATION WITHHELD`, `COORDINATE WITHHELD`. See
  `preliminary-site-assessment-kit/docs/NAMING_AND_DISCLOSURE.md`.
- Work is labelled `Study` (learning and exploring) or `Applied` (real project
  work).
- Avoid em dashes in submitted copy; commas, colons, semicolons and brackets do
  the job.

## Documentation map

| Document | What it covers |
| --- | --- |
| `definitions/README.md` | Index to the five Grasshopper definitions and the shared way their guides are written |
| `definitions/*/README.md` | Step-by-step rebuild guides: what each definition does, the logic chain, settings, checkpoints and limits |
| `models/layer-standard/scripts/README.md` | The Rhino and FreeCAD macros: what the layer table encodes, how to run the tools, how to extend them |
| `preliminary-site-assessment-kit/README.md` | What the kit is for, the two evidence tiers, what one run produces, quick start and folder map |
| `preliminary-site-assessment-kit/LIMITATIONS.md` | What the kit is not, and what each output can and cannot support |
| `preliminary-site-assessment-kit/ROADMAP.md` | Phases from baseline to reviewed regulatory corpus, with current status |
| `preliminary-site-assessment-kit/CONTRIBUTING.md` | How to add a heuristic, a metric or a panel field, and how to run the tests |
| `preliminary-site-assessment-kit/CHANGELOG.md` | Version history |
| `preliminary-site-assessment-kit/docs/PLUGIN_ARCHITECTURE.md` | How the QGIS plugin sits around the portable engine and why it runs in one process |
| `preliminary-site-assessment-kit/docs/NAMING_AND_DISCLOSURE.md` | Public labels, display overrides and what must not be published |
| `preliminary-site-assessment-kit/docs/THREADS.md` | The research threads this kit belongs to and the evidence rule they share |
| `preliminary-site-assessment-kit/inputs/README.md` | The files the kit expects, their formats and what happens when one is missing |
| `preliminary-site-assessment-kit/qgis_plugin/site_assessment/README.md` | Installing and using the QGIS plugin scaffold |

## Publishing

GitHub Pages serves the `main` branch from the repository root at
`https://oluwatob1loba.github.io/Portfolio/`. Commit and push to `main` to
publish.

Before pushing, check that local links and image paths resolve, that new images
have alt text and dimensions, that videos have controls and a poster, and that
`site.js` and `lightbox.js` still pass a syntax check.

The repository has no root licence file. The preliminary site assessment kit
carries its own MIT licence in `preliminary-site-assessment-kit/LICENSE`.

# Portfolio

A working portfolio of architectural and urban design projects.

The site brings together model studies, drawing sets, parametric studies and a
GIS case study. The models section covers Villa Savoye, a townhouse study, a
pair of floor plans, a measured first-floor study in Magodo, Lagos, and a CAD
layer standard with level tagging. The
Parametric Studies section collects five Grasshopper definitions with their
images and action media. The site-assessment page documents a twelve-sheet A2
site assessment and a seven-page A3 diagnostics atlas for early-stage design
discussions, with its own MIT licence.
A current résumé is available as a PDF.

Browse the sections from the homepage.

## Pages

- `index.html`: homepage
- `computational.html`: five Grasshopper definitions
- `models/villa-savoye.html`, `models/townhouse.html`, `models/floor-plan.html`,
  `models/asbuilt-fstflr.html`, `models/layer-standard.html`: model, drawing
  and CAD pages
- `preliminary-site-assessment-kit.html`: GIS case study
- `404.html`: GitHub Pages fallback page

`models/layer-standard/scripts/` holds the three downloadable macros for the
Layer Standard & Level Tagging page: a Rhino layer table, a Rhino level tagging
tool and a FreeCAD layer table macro, with a short README.

Every page uses `styles-v34.css`. `favicon.svg`, `robots.txt`, `sitemap.xml` and
`lightbox.js` are served from the repository root. Page metadata includes a
canonical URL and Open Graph tags pointing at
`https://oluwatob1loba.github.io/Portfolio/`.

Article pages load `lightbox.js`, a small dependency-free image viewer. Click
an image to open the original file at full size. Use `+`, `-` or the mouse
wheel to zoom, drag to pan, the arrow keys to move between images, `0` to fit,
and Escape to close. The viewer shows the current zoom level. Where a vector
source exists, a `Sharp PDF` button opens that exact page of the PDF, because
a raster cannot become sharper than its pixels. Drawings keep their direct
links as a fallback when JavaScript is disabled.

The site-assessment case study has a sheet reader with twelve page buttons.
It displays `preliminary-site-assessment-kit/example_output.pdf` inline; the
`Open sheet in a new tab` link follows the selected page as a fallback for
browsers that do not display PDFs inline. Each content page ends with a
previous / index / next rail, driven only by relative links.

## Publishing

GitHub Pages serves the `main` branch from the repository root at
`https://oluwatob1loba.github.io/Portfolio/`. Commit and push to `main` to
publish changes. Keep filenames lowercase and hyphenated, keep `alt` text on
every image, and keep `controls` and `poster` on every video.

# Preliminary Site Assessment

A worked 12-page example of a first site assessment for one small plot, and the
early kit that made it.

**Status: early.** So far it has only been run inside this project. Use it to
learn from or to try, with an AI agent you are comfortable working with. Check
every page against your own plot before you rely on it.

![Page 1 of the example book](example_page1.png)

[Open the 12-page example (PDF)](example_book.pdf)

## What it makes

One A4 PDF in plain words. Page 1 gives the answer. The six middle pages cover
what is around the plot, its size and shape, its levels, water, sun and air.
The last pages put everything on one plan, say what to do, list what to check
and name where the information came from.

## Where it stands

| Works today | Still early |
|---|---|
| Plot corners, planned house corners and one map point are enough to run it | You fill in a technical settings file. It does not check for mistakes |
| Plot size, gaps and sun positions are calculated | Your page 11 answers do not change the book yet |
| Wind data is downloaded for your map point | Neighbouring buildings and ground height need files you supply |
| Every page can be printed on A4 | The map zone is fixed. It covers 0 to 6 degrees east, which includes Lagos but not Abuja |

The design advice is drawn from the Building Energy Efficiency Guideline for
Nigeria (2016) and ordinary practice. It has been worked through on one measured
plot. Treat it as a starting point, not a design standard.

Not known yet: how long setup takes a newcomer, or where they get stuck.

The findings carry one of four marks:

| Mark | Meaning |
|---|---|
| Measured | Somebody measured it on site. The book says who, when and with what. |
| Worked out | Calculated from measurements or public data. |
| Assumed | A stand-in so that we could draw. Replace it. |
| Not known | Nobody checked yet. We do not guess. |

## What you need

- Windows with OSGeo4W (QGIS, GDAL, Python) and Google Chrome or Edge.
- One settings file, `site.yml`. Start from `site.example.yml`.
- Wind data is downloaded from Open-Meteo. Neighbouring buildings (Google Open Buildings) and ground height are optional files that you download and point to.

The kit is easiest with an AI agent that can edit `site.yml` and run commands
with you. You supply the measured facts, check the pages and make the decisions.

## How to run

1. Copy `site.example.yml` to `site.yml` and fill in your plot corners and
   what you know. Local metres, origin at the north-west corner, south negative.
2. Open OSGeo4W Shell and run:

   `python run.py site.yml --book --book-pdf`

3. Read `outputs/example_site/08_layouts/book.pdf` (or the output folder set in your `site.yml`).

For a rough first look from a map trace, use `site.low_input.yml` instead.

## What it is not

Not a land survey, title check, flood study, soil report, planning approval or
building design. It is a first look, made before design starts.

## Credits

Data credits are printed on page 12 of every book. The data has its own terms:
Google Open Buildings (CC BY 4.0 or ODbL), Open-Meteo (CC BY 4.0), and the
terrain product named in your settings file. Window and shade advice comes
from the Building Energy Efficiency Guideline for Nigeria (2016).

## Licence

MIT for the code. Data credits are listed apart from the licence.

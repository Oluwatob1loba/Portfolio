# Preliminary Site Assessment

A 12-page book about one small plot. It says what the plot is like, what helps,
what limits, what is not known, and what to check before spending money.

![Page 1 of the example book](example_page1.png)

[Open the 12-page example (PDF)](example_book.pdf)

## What it makes

One A4 PDF in plain words. Page 1 gives the answer. The six middle pages cover
what is around the plot, its size and shape, its levels, water, sun and air.
The last pages put everything on one plan, say what to do, list what to check
and name where every number came from.

All numbers carry one of four marks:

| Mark | Meaning |
|---|---|
| Measured | Somebody measured it on site. The book says who, when and with what. |
| Worked out | Calculated from measurements or public data. |
| Assumed | A stand-in so that we could draw. Replace it. |
| Not known | Nobody checked yet. We do not guess. |

## What you need

- Windows with OSGeo4W (QGIS, GDAL, Python) and Google Chrome or Edge.
- One settings file, `site.yml`. Start from `site.example.yml`.
- Free public data is fetched when needed: Open Buildings, Open-Meteo wind and
  a terrain grid you supply or point to.

An AI assistant can fill `site.yml` with you, run the kit and check the pages.
You supply the measured facts and make the decisions.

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

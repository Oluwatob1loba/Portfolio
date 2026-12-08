"""Merge the twelve sheet PDFs into one A2 presentation document.

Uses the system Python (pypdf is not installed in the OSGeo4W Python used by
build_sheets.py). Also verifies page size and selectable text.
"""

import os

from pypdf import PdfReader, PdfWriter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "08_layouts")
MERGED = os.path.join(OUT, "{{PREFIX}}_sheets_01-12.pdf")

writer = PdfWriter()
for number in range(1, 13):
    path = os.path.join(OUT, f"sheet_{number:02d}.pdf")
    reader = PdfReader(path)
    assert len(reader.pages) == 1, f"{path} has {len(reader.pages)} pages"
    box = reader.pages[0].mediabox
    width_mm = float(box.width) / 72 * 25.4
    height_mm = float(box.height) / 72 * 25.4
    assert abs(width_mm - 594) < 2 and abs(height_mm - 420) < 2, (
        f"{path} is {width_mm:.1f} x {height_mm:.1f} mm, expected A2 landscape"
    )
    text = " ".join((reader.pages[0].extract_text() or "").split())
    assert "SHEET" in text and "DESIGN RESPONSE" in text, f"{path} has no readable title block"
    assert "{{PREFIX}}-" in text and "PRELIMINARY" in text, f"{path} has no submission title block"
    writer.add_page(reader.pages[0])
    print(f"SHEET {number:02d}  {width_mm:.1f} x {height_mm:.1f} mm  text chars={len(text)}")

with open(MERGED, "wb") as handle:
    writer.write(handle)

check = PdfReader(MERGED)
print("MERGED:", MERGED)
print("PAGES:", len(check.pages))
print("SIZE:", os.path.getsize(MERGED), "bytes")

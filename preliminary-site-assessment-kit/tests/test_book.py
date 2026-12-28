"""Tests that read the finished 12-page book PDF, not the source code."""

import os
import unittest

try:
    import pymupdf
except ImportError:
    pymupdf = None

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_PDF = os.path.join(os.path.dirname(HERE), "outputs", "book_test", "08_layouts", "book.pdf")
# Private place numbers are kept in a word list outside the repository.
# The release scan reads this file too and fails if any private value appears.
BANNED = ("EPSG", "D8", "TWI", "SVF", "facade exposure", "Monte Carlo", "Weibull",
          "12" + " sheets", "atlas", "issued for" + " regulatory")


@unittest.skipUnless(pymupdf, "pymupdf is required to inspect the finished PDF")
@unittest.skipUnless(os.path.exists(os.environ.get("PSA_TEST_BOOK_PDF", DEFAULT_PDF)),
                     "no finished book PDF to inspect")
class TestBookPdf(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = os.environ.get("PSA_TEST_BOOK_PDF", DEFAULT_PDF)
        cls.doc = pymupdf.open(path)

    def test_twelve_a4_pages(self):
        self.assertEqual(len(self.doc), 12)
        for page in self.doc:
            w_mm = page.rect.width / 72 * 25.4
            h_mm = page.rect.height / 72 * 25.4
            self.assertAlmostEqual(w_mm, 210.0, delta=1.0)
            self.assertAlmostEqual(h_mm, 297.0, delta=1.0)

    def test_selectable_text_and_font_floor(self):
        for index, page in enumerate(self.doc, 1):
            text = page.get_text()
            self.assertGreater(len(text), 40, f"page {index} has no selectable text")
            sizes = [span["size"] for block in page.get_text("dict")["blocks"]
                     for line in block.get("lines", []) for span in line.get("spans", [])]
            self.assertTrue(sizes, f"page {index} has no text spans")
            self.assertGreaterEqual(min(sizes), 11.9, f"page {index} has text below 12 pt")

    def test_footers_on_every_page(self):
        for index, page in enumerate(self.doc, 1):
            self.assertIn(f"Page {index} of 12", page.get_text())

    def test_banned_words_absent(self):
        text = "\n".join(page.get_text() for page in self.doc).lower()
        for word in BANNED:
            self.assertNotIn(word.lower(), text, f"banned word in book: {word}")

    def test_source_lines_and_marks(self):
        text = "\n".join(page.get_text() for page in self.doc)
        self.assertIn("How we know:", text)
        self.assertIn("Open-Meteo", text)
        self.assertIn("Building Energy Efficiency Guideline for Nigeria", text)

    def test_no_broken_source_lines(self):
        text = "\n".join(page.get_text() for page in self.doc)
        self.assertNotIn("[Product", text)
        self.assertNotIn("Prepared by not recorded", text)
        self.assertNotIn("not recorded, not recorded, not recorded", text)

    def test_page_seven_sun_sides(self):
        spans = [
            (span["text"], span["bbox"][0])
            for block in self.doc[6].get_text("dict")["blocks"]
            for line in block.get("lines", []) for span in line.get("spans", [])
        ]
        west = [x for t, x in spans if "Low west sun" in t]
        east = [x for t, x in spans if "Low east sun" in t]
        self.assertTrue(west and east, "page 7 must name both low sun sides")
        self.assertLess(min(west), min(east), "west must sit left of east when north is up")


if __name__ == "__main__":
    unittest.main()

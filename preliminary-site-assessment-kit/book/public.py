"""Public switch for the 12-page book.

Swaps in invented neighbours, drops area-wide figures and metadata, sets the
public footer, and refuses to issue the book if a private word or coordinate
is found. The private word list lives outside the repository.
"""

import json
import os
import re

COORD_PATTERN = re.compile(r"\b(?:5[0-9]{5}\.\d+|73[0-9]{4}\.\d+|6\.6[0-9]{3}|3\.[34][0-9]{3})\b")


def invented_neighbours(plot, gap=3.0, depth=10.0):
    """Deterministic rectangular blocks around the plot, never real outlines."""
    xs = [p[0] for p in plot]
    ys = [p[1] for p in plot]
    minx, maxx, miny, maxy = min(xs), max(xs), min(ys), max(ys)
    w = maxx - minx
    return [
        [[minx - gap - depth, maxy + gap], [minx - gap, maxy + gap],
         [minx - gap, miny - gap], [minx - gap - depth, miny - gap]],
        [[maxx + gap, maxy + gap], [maxx + gap + depth, maxy + gap],
         [maxx + gap + depth, miny - gap], [maxx + gap, miny - gap]],
        [[minx - gap, maxy + gap + depth], [minx + w / 2, maxy + gap + depth],
         [minx + w / 2, maxy + gap], [minx - gap, maxy + gap]],
        [[minx + w / 2 + gap, maxy + gap + depth], [maxx + gap + depth, maxy + gap + depth],
         [maxx + gap + depth, maxy + gap], [minx + w / 2 + gap, maxy + gap]],
        [[minx - gap, miny - gap - depth], [minx + w / 2, miny - gap - depth],
         [minx + w / 2, miny - gap], [minx - gap, miny - gap]],
        [[minx + w / 2 + gap, miny - gap - depth], [maxx + gap + depth, miny - gap - depth],
         [maxx + gap + depth, miny - gap], [minx + w / 2 + gap, miny - gap]],
    ]


def apply_public(data, word_list_path=None):
    """Return a sanitised copy of book_data ready for public release."""
    data = json.loads(json.dumps(data))
    data["book"]["public"] = True
    data["book"]["invented_neighbours"] = True
    data["geometry"]["neighbours"] = invented_neighbours(data["geometry"]["plot"])
    data["values"].pop("context_coverage_pct", None)
    data["context_conflicts"] = 0
    data["context_conflict_note"] = ""
    data["survey"]["measured_by"] = "two people from the design team"
    for source in data["sources"]:
        if source["id"] == "plot_shape":
            source["credit"] = "two people from the design team"
        elif source["id"] == "buildings":
            source["product"] = "Not used: neighbours are invented for this example"
            source["date"] = "Not used"
            source["licence"] = "Not used"
            source["credit"] = "Not used"
    check_private(data, word_list_path)
    return data


def load_private_words(word_list_path=None):
    """Load the private word list. A missing or empty list is a hard stop."""
    path = word_list_path or os.environ.get("PSA_PRIVATE_WORDS")
    if not path or not os.path.exists(path):
        raise ValueError("Private word list not found. Set PSA_PRIVATE_WORDS before building a public release.")
    with open(path, encoding="utf-8") as handle:
        words = [line.strip() for line in handle if line.strip() and not line.startswith("#")]
    if not words:
        raise ValueError(f"Private word list is empty: {path}")
    return words


def check_private(data, word_list_path=None):
    words = load_private_words(word_list_path)
    text = json.dumps(data, ensure_ascii=False)
    for word in words:
        if word.lower() in text.lower():
            raise ValueError(f"Private word found in public book data: {word}")
    match = COORD_PATTERN.search(text)
    if match:
        raise ValueError(f"Coordinate-like text found in public book data: {match.group(0)}")
    return True

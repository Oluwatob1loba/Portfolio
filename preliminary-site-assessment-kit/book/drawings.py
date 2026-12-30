"""Eight SVG drawings made from book_data.json.

One base plan function makes every plan drawing. All coordinates are local
metres, so nothing here carries a place, a UTM coordinate or an absolute path.
"""

import math

INK = "#20262B"
MUTED = "#5A6468"
RED = "#A8432A"
PLOT_FILL = "#FBF7EE"
HOUSE_FILL = "#EBD3C8"
NEIGHBOUR = "#DEDDD6"
BLUE = "#23677F"
OCHRE = "#B97A0E"
OCHRE_TEXT = "#8A5A08"
GREEN = "#4F7048"

ALLOWED_SCALES = (100, 150, 200, 250, 300, 500, 1000, 2000, 5000, 10000)
NICE_BAR_M = (1, 2, 5, 10, 20, 50, 100, 200, 500, 1000)


def choose_scale(data, w, h, pad_x=16.0, pad_y=22.0, show_neighbours=False):
    """Pick the largest allowed scale that keeps the whole plot inside the frame."""
    pts = [(float(x), float(y)) for x, y in data["geometry"]["plot"]]
    if show_neighbours:
        for ring in data["geometry"]["neighbours"]:
            pts.extend((float(x), float(y)) for x, y in ring)
    width_m = max(p[0] for p in pts) - min(p[0] for p in pts)
    height_m = max(p[1] for p in pts) - min(p[1] for p in pts)
    usable_w = max(w - 2 * pad_x, 10.0)
    usable_h = max(h - 2 * pad_y, 10.0)
    for scale in ALLOWED_SCALES:
        s = 1000.0 / scale
        if width_m * s <= usable_w and height_m * s <= usable_h:
            return scale
    return ALLOWED_SCALES[-1]


def bar_length(scale):
    """Pick a round bar length that prints between 18 and 40 mm."""
    for metres in NICE_BAR_M:
        length = metres * 1000.0 / scale
        if length >= 18.0:
            return min(metres, 500) if length <= 40.0 else metres
    return NICE_BAR_M[-1]


def _svg_open(w, h, title):
    return [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:g} {h:g}" '
            f'width="{w:g}mm" height="{h:g}mm" role="img" aria-label="{title}">',
            f'<rect x="0" y="0" width="{w:g}" height="{h:g}" fill="#ffffff"/>']


def _text(x, y, label, size=4.3, fill=INK, anchor="start", weight=400):
    size = max(float(size), 4.3)  # 12 pt floor at 1 SVG unit = 1 mm
    return (f'<text x="{x:.2f}" y="{y:.2f}" font-family="Source Sans 3" '
            f'font-size="{size:g}" fill="{fill}" text-anchor="{anchor}" '
            f'font-weight="{weight}" stroke="none">{label}</text>')


def _north_arrow(x, y):
    return (f'<g transform="translate({x:.2f},{y:.2f})" stroke="{INK}" fill="none">'
            f'<path d="M0 12 L0 0 M-2.2 4 L0 0 L2.2 4" stroke-width="0.45"/>'
            f'{_text(0, -1.8, "N", 4.3, INK, "middle", 400)}</g>')


def _scale_bar(x, y, scale, max_m=10):
    length = max_m * 1000.0 / scale
    half = length / 2.0
    return (f'<g transform="translate({x:.2f},{y:.2f})">'
            f'<rect x="0" y="0" width="{half:.2f}" height="1.6" fill="{INK}"/>'
            f'<rect x="{half:.2f}" y="0" width="{half:.2f}" height="1.6" fill="#ffffff" stroke="{INK}" stroke-width="0.25"/>'
            f'{_text(0, 4.2, "0", 2.8, MUTED, "middle")}'
            f'{_text(length, 4.2, f"{max_m:g} m", 2.8, MUTED, "middle")}'
            f'{_text(length / 2, 4.2, f"{max_m / 2:g}", 2.8, MUTED, "middle")}</g>')


def _polygon(points, fill, stroke, width=0.5, dash=""):
    if not points or len(points) < 3:
        return ""
    d = " ".join(f"{x:.2f},{y:.2f}" for x, y in points)
    dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<polygon points="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{width}"{dash_attr}/>'


def _frame(data, w, h, scale, title, show_house=True, show_neighbours=False,
           show_road=True, max_bar_m=None, shift_y=0.0, show_scale=True):
    """Build one north-up plan inside a w x h mm frame at 1:scale."""
    if scale is None:
        scale = choose_scale(data, w, h, show_neighbours=show_neighbours)
    s = 1000.0 / scale
    plot = [(float(x), float(y)) for x, y in data["geometry"]["plot"]]
    house = [(float(x), float(y)) for x, y in data["geometry"]["house"]]
    all_pts = list(plot)
    if show_neighbours:
        for ring in data["geometry"]["neighbours"]:
            all_pts.extend((float(x), float(y)) for x, y in ring)
    minx = min(p[0] for p in all_pts)
    maxx = max(p[0] for p in all_pts)
    miny = min(p[1] for p in all_pts)
    maxy = max(p[1] for p in all_pts)
    pad = 8.0
    ox = (w - (maxx - minx) * s) / 2.0 - minx * s
    oy = (h - (maxy - miny) * s) / 2.0 + maxy * s + shift_y

    def tr(point):
        return (ox + point[0] * s, oy - point[1] * s)

    out = _svg_open(w, h, title)
    road_sides = data["geometry"]["road_sides"]
    if show_road:
        for side in road_sides:
            p0, p1 = tr((minx, maxy)), tr((maxx, miny))
            if side in ("front", "north"):
                out.append(f'<rect x="{p0[0]-1:.2f}" y="{p0[1]-7:.2f}" width="{p1[0]-p0[0]+2:.2f}" height="6" fill="#F1F2F0"/>')
                out.append(_text((p0[0]+p1[0])/2, p0[1]-2.4, f"Road ({side})", 2.8, MUTED, "middle"))
            elif side in ("back", "south"):
                out.append(f'<rect x="{p0[0]-1:.2f}" y="{p1[1]+1:.2f}" width="{p1[0]-p0[0]+2:.2f}" height="6" fill="#F1F2F0"/>')
                out.append(_text((p0[0]+p1[0])/2, p1[1]+5, f"Road ({side})", 2.8, MUTED, "middle"))
            elif side == "west":
                out.append(f'<rect x="{p0[0]-7:.2f}" y="{p0[1]-1:.2f}" width="6" height="{p1[1]-p0[1]+2:.2f}" fill="#F1F2F0"/>')
                out.append(_text(p0[0]-4, (p0[1]+p1[1])/2, "Road (west)", 2.8, MUTED, "middle"))
            elif side == "east":
                out.append(f'<rect x="{p1[0]+1:.2f}" y="{p0[1]-1:.2f}" width="6" height="{p1[1]-p0[1]+2:.2f}" fill="#F1F2F0"/>')
                out.append(_text(p1[0]+4, (p0[1]+p1[1])/2, "Road (east)", 2.8, MUTED, "middle"))
    if show_neighbours:
        for ring in data["geometry"]["neighbours"]:
            pts = [tr((float(x), float(y))) for x, y in ring]
            out.append(_polygon(pts, NEIGHBOUR, MUTED, 0.25))
    out.append(_polygon([tr(p) for p in plot], PLOT_FILL, RED, 0.55))
    if show_house and house:
        pts = [tr(p) for p in house]
        out.append(_polygon(pts, HOUSE_FILL, INK, 0.55))
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        out.append(_text(cx, cy, "Planned house" if data["survey"]["house_status"] != "existing" else "House",
                         3.0, INK, "middle"))
    out.append(_north_arrow(w - 9, 12))
    if show_scale:
        bar_m = max_bar_m or bar_length(scale)
        out.append(_scale_bar(6, h - 10, scale, bar_m))
    out.append(_text(w - 6, h - 3.5, f"1:{scale}", 4.3, MUTED, "end"))
    return out, tr, (minx, maxx, miny, maxy)


def _finish(parts):
    parts.append("</svg>")
    return "\n".join(parts)


def page_1(data, w=86, h=144):
    scale = choose_scale(data, w, h, pad_x=18, pad_y=24)
    parts, tr, _ = _frame(data, w, h, scale, "Plot and planned house", show_road=True)
    return _finish(parts)


def page_3(data, w=178, h=104):
    plot = data["geometry"]["plot"]
    pw = max(p[0] for p in plot) - min(p[0] for p in plot)
    ph = max(p[1] for p in plot) - min(p[1] for p in plot)
    scale = 1000
    while scale < ALLOWED_SCALES[-1] and (pw * 1000 / scale > w - 28 or ph * 1000 / scale > h - 22):
        scale = ALLOWED_SCALES[ALLOWED_SCALES.index(scale) + 1]
    parts, tr, _ = _frame(data, w, h, scale, "Neighbourhood plan", show_neighbours=True)
    return _finish(parts)


def page_4(data, w=178, h=140):
    scale = choose_scale(data, w, h, pad_x=34, pad_y=20)
    parts, tr, bounds = _frame(data, w, h, scale, "Plot dimensions", shift_y=8.0)
    minx, maxx, miny, maxy = bounds
    v = data["values"]
    # Dimension lines for width, depth and the tightest gaps.
    top = tr((minx, maxy))[1]
    bot = tr((minx, miny))[1]
    left = tr((minx, maxy))[0]
    right = tr((maxx, maxy))[0]
    parts.append(f'<line x1="{left:.2f}" y1="{top-11:.2f}" x2="{right:.2f}" y2="{top-11:.2f}" stroke="{INK}" stroke-width="0.3"/>')
    parts.append(_text((left+right)/2, top-13, v["plot_width_m"]["show"], 3.0, INK, "middle"))
    parts.append(f'<line x1="{right+10:.2f}" y1="{top:.2f}" x2="{right+10:.2f}" y2="{bot:.2f}" stroke="{INK}" stroke-width="0.3"/>')
    parts.append(_text(right+12, (top+bot)/2, v["plot_depth_m"]["show"], 3.0, INK, "middle"))
    for index, (side, label) in enumerate((("front", "Front"), ("back", "Back"),
                                           ("west", "West"), ("east", "East"))):
        show = v.get(f"gap_{side}_min_m", {}).get("show", "")
        if show:
            parts.append(_text(4, 26 + index * 7, f"{label} {show}", 4.3, INK))
    return _finish(parts)


def page_5(data, w=178, h=104):
    parts = _svg_open(w, h, "Indicative ground section")
    fall_item = data["values"]["plot_fall_m"]
    fall = fall_item["show"] if fall_item.get("mark") != "assumed" else ""
    slope = 16.0 if fall else 0.0
    parts.append(f'<path d="M18 38 L160 {38 + slope:.1f}" stroke="{RED}" stroke-width="0.7" stroke-dasharray="3,2" fill="none"/>')
    if data["geometry"].get("house"):
        parts.append(f'<rect x="44" y="24" width="88" height="22" fill="{HOUSE_FILL}" stroke="{INK}" stroke-width="0.5"/>')
        parts.append(_text(88, 38, "Planned house", 3.2, INK, "middle"))
    parts.append(_text(18, 33, "Front (road)", 3.0, MUTED))
    parts.append(_text(160, 38 + slope + 5, "Back", 3.0, MUTED, "end"))
    parts.append(_text(89, 78, fall or "Ground levels not measured", 3.2, RED, "middle"))
    parts.append(_text(89, 86, "Dashed ground line is indicative only", 2.8, MUTED, "middle"))
    return _finish(parts)


def page_6(data, w=178, h=104):
    scale = choose_scale(data, w, h, pad_x=26, pad_y=10)
    parts, tr, bounds = _frame(data, w, h, scale, "Rain and water")
    minx, maxx, miny, maxy = bounds
    cx = (minx + maxx) / 2
    for frac in (0.25, 0.5, 0.75):
        x0, y0 = tr((minx + (maxx - minx) * frac, maxy - 1.5))
        parts.append(f'<path d="M{x0:.2f} {y0:.2f} l0 7 m-1.6 -2 l1.6 2 l1.6 -2" stroke="{BLUE}" stroke-width="0.5" fill="none"/>')
    p = tr((cx, miny + 1.5))
    parts.append(f'<circle cx="{p[0]:.2f}" cy="{p[1]:.2f}" r="3.5" fill="{BLUE}" opacity="0.25"/>')
    parts.append(_text(p[0] + 6, p[1], "Rain may collect here", 3.0, BLUE))
    parts.append(_text(6, h - 15, "Flood mark and water depth: not known", 3.0, RED))
    return _finish(parts)


def page_7(data, w=178, h=104):
    scale = choose_scale(data, w, h, pad_x=20, pad_y=24)
    parts, tr, (minx, maxx, miny, maxy) = _frame(data, w, h, scale, "Sun path", show_scale=True)
    cx, cy = tr(((minx + maxx) / 2, (miny + maxy) / 2))
    pw_s = (maxx - minx) * 1000.0 / scale
    ph_s = (maxy - miny) * 1000.0 / scale
    r = min(max(pw_s, ph_s) / 2.0 + 8.0, (h - 34) / 2.0)
    r = max(r, 26.0)
    cx = min(max(cx, r + 8), w - r - 8)
    cy = min(max(cy, r + 14), h - r - 14)
    parts.append(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r:.2f}" fill="none" stroke="{MUTED}" stroke-width="0.35"/>')
    # Low east and west sun bands on the south half of the path
    parts.append(f'<path d="M{cx-r:.2f} {cy:.2f} A{r:.2f} {r:.2f} 0 0 0 {cx-r*0.5:.2f} {cy+r*0.866:.2f}" fill="none" stroke="{OCHRE}" stroke-width="3" opacity="0.35"/>')
    parts.append(f'<path d="M{cx+r*0.5:.2f} {cy+r*0.866:.2f} A{r:.2f} {r:.2f} 0 0 0 {cx+r:.2f} {cy:.2f}" fill="none" stroke="{OCHRE}" stroke-width="3" opacity="0.35"/>')
    parts.append(_text(cx - r - 1, cy + r * 0.55, "Low west sun", 2.9, OCHRE_TEXT, "end"))
    parts.append(_text(cx + r + 1, cy + r * 0.55, "Low east sun", 2.9, OCHRE_TEXT, "start"))
    parts.append(_text(cx, cy - r - 3, "Noon sun high all year", 3.0, OCHRE_TEXT, "middle"))
    return _finish(parts)


def page_8(data, w=178, h=104):
    scale = choose_scale(data, w, h, pad_x=26, pad_y=10)
    parts, tr, bounds = _frame(data, w, h, scale, "Breeze and cross-ventilation")
    minx, maxx, miny, maxy = bounds
    x0, y0 = tr((minx - 4, miny - 3))
    x1, y1 = tr((maxx + 4, maxy + 3))
    parts.append(f'<line x1="{x0:.2f}" y1="{y0:.2f}" x2="{x1:.2f}" y2="{y1:.2f}" stroke="{BLUE}" stroke-width="0.7" marker-end="url(#arrow)"/>')
    parts.append(f'<defs><marker id="arrow" markerWidth="5" markerHeight="5" refX="4" refY="2.5" orient="auto"><path d="M0 0 L5 2.5 L0 5 z" fill="{BLUE}"/></marker></defs>')
    raw = str(data["values"].get("wind_prevailing", {}).get("value") or "").upper()
    words = {"N": "north", "S": "south", "E": "east", "W": "west", "NE": "north-east",
             "NW": "north-west", "SE": "south-east", "SW": "south-west"}
    opposite = {"N": "S", "S": "N", "E": "W", "W": "E", "NE": "SW",
                "SW": "NE", "NW": "SE", "SE": "NW"}
    label = words.get(raw, raw) if raw else ""
    to_word = words.get(opposite.get(raw, ""), "")
    caption = (f"From {label}, blowing {to_word} (regional model)" if label and to_word else
               f"Main breeze: {label} (regional model)" if label else "Main breeze: not known")
    parts.append(_text(6, h - 15, caption, 3.0, BLUE))
    return _finish(parts)


def page_9(data, w=178, h=188):
    scale = choose_scale(data, w, h, pad_x=18, pad_y=18)
    parts, tr, bounds = _frame(data, w, h, scale, "Everything on one plan", show_road=False, show_scale=True)
    for issue in data["issues"]:
        where = issue.get("where") or [0, 0]
        x, y = tr((float(where[0]), float(where[1])))
        colour = GREEN if issue["kind"] == "help" else RED
        if issue["found"].startswith("Rain"):
            colour = BLUE
        elif issue["found"].startswith("Low"):
            colour = OCHRE
        parts.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="3.6" fill="{colour}"/>')
        parts.append(_text(x, y, str(issue["n"]), 4.3, "#ffffff", "middle", 400))
    return _finish(parts)


DRAWINGS = {
    1: page_1, 3: page_3, 4: page_4, 5: page_5,
    6: page_6, 7: page_7, 8: page_8, 9: page_9,
}

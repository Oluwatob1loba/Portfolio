"""Lay out the 12 A4 pages from book_data.json and print them to one PDF."""

import html
import os
import shutil
import subprocess

from . import drawings

HERE = os.path.dirname(os.path.abspath(__file__))

DIR_WORDS = {
    "N": "north", "S": "south", "E": "east", "W": "west",
    "NE": "north-east", "NW": "north-west", "SE": "south-east", "SW": "south-west",
}
ROAD_WORDS = {
    "front": "front (top)", "north": "north (top)",
    "back": "back (bottom)", "south": "south (bottom)",
    "west": "west (left)", "east": "east (right)",
}


def find_browser():
    """Find Chrome or Edge for headless A4 printing."""
    candidates = (
        os.environ.get("PSA_BROWSER"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        shutil.which("chrome"),
        shutil.which("msedge"),
    )
    for candidate in candidates:
        if candidate and os.path.exists(candidate):
            return candidate
    raise RuntimeError("No Chrome or Edge found. Set PSA_BROWSER to a browser executable.")

MARKS = {
    "measured": '<svg class="mark" viewBox="0 0 10 10" width="4.4mm" height="4.4mm"><circle cx="5" cy="5" r="4" fill="#20262B"/></svg>',
    "worked_out": '<svg class="mark" viewBox="0 0 10 10" width="4.4mm" height="4.4mm"><circle cx="5" cy="5" r="4" fill="#ffffff" stroke="#20262B" stroke-width="1"/><path d="M1 5 A4 4 0 0 1 9 5 z" fill="#20262B"/></svg>',
    "assumed": '<svg class="mark" viewBox="0 0 10 10" width="4.4mm" height="4.4mm"><circle cx="5" cy="5" r="4" fill="#ffffff" stroke="#20262B" stroke-width="1"/></svg>',
    "not_known": '<svg class="mark" viewBox="0 0 10 10" width="4.4mm" height="4.4mm"><rect x="1" y="1" width="8" height="8" fill="#A8432A"/><text x="5" y="8" font-size="10" fill="#ffffff" text-anchor="middle" font-family="Source Sans 3">?</text></svg>',
}


def esc(text):
    return html.escape(str(text or ""))


def mark(m):
    return MARKS.get(m, MARKS["not_known"])


def bullet(text, m):
    return f'<li>{mark(m)}<span>{esc(text)}</span></li>'


def value(data, key):
    return data["values"].get(key, {}).get("show", "")


def direction(data, key):
    raw = str(data["values"].get(key, {}).get("value") or "")
    return DIR_WORDS.get(raw.upper(), raw) if raw else ""


OPPOSITE_DIRS = {"N": "S", "NE": "SW", "E": "W", "SE": "NW",
                 "S": "N", "SW": "NE", "W": "E", "NW": "SE"}


def wind_travel_word(data):
    raw = str(data["values"].get("wind_prevailing", {}).get("value") or "").upper()
    return DIR_WORDS.get(OPPOSITE_DIRS.get(raw, ""), "")


def source_by_id(data, source_id):
    for source in data["sources"]:
        if source.get("id") == source_id:
            return source
    return None


def source_text(source):
    if not source:
        return ""
    product = str(source.get("product") or "").strip()
    if product.lower().startswith("not used"):
        return product + "."
    parts = []
    for field in ("credit", "date", "product", "licence"):
        text = str(source.get(field) or "").strip().rstrip(".")
        if text and text.lower() not in ("not recorded", "not applicable", "not supplied", "not used"):
            parts.append(text)
    if not parts:
        return ""
    parts[0] = parts[0][0].upper() + parts[0][1:]
    return ". ".join(parts) + "."


def measured_sentence(data):
    """One honest sentence from who, when and with what, naming any gap."""
    survey = data["survey"]
    if data["book"].get("invented_plot"):
        return "Invented plot for demonstration. Nobody measured it on site."
    who = str(survey.get("measured_by") or "").strip()
    when = str(survey.get("measured_on") or "").strip()
    tool = str(survey.get("measured_with") or "").strip()
    basis = str(survey.get("measurement_basis") or "measured").lower()
    missing = [label for label, part in (("who", who), ("when", when), ("with what", tool)) if not part]
    if basis == "assumed" or (not who and not when and not tool):
        note = " Not recorded: " + ", ".join(missing) + "." if missing else ""
        return "Plot sizes estimated from a map, not measured on site." + note
    if not missing:
        return (f"Plot sizes measured by {who} in {when} with a {tool}. "
                "Not a land survey. A registered surveyor must confirm the corners.")
    parts = []
    if who:
        parts.append(f"by {who}")
    if when:
        parts.append(f"in {when}")
    if tool:
        parts.append(f"with a {tool}")
    return ("Plot sizes measured " + " ".join(parts) + ". Not recorded: "
            + ", ".join(missing) + ". Not a land survey.")


def footer(data, n):
    if data["book"].get("invented_plot"):
        left = "Invented plot, for demonstration."
    elif data["book"]["public"]:
        left = "Real plot, place withheld. Neighbours are invented."
    else:
        left = data["book"]["title"]
    return f'<div class="footer"><span>{esc(left)}</span><span>Page {n} of 12</span></div>'


def page(data, n, body, compact=False):
    cls = "page compact" if compact else "page"
    return f'<section class="{cls}">{body}{footer(data, n)}</section>'


def drawing(svg):
    return f'<div class="drawing">{svg}</div>'


def two_col(left, right):
    return f'<div class="two-col"><div>{left}</div><div>{right}</div></div>'


def col_heading(text):
    return f'<h3>{esc(text)}</h3>'


def source_line(text):
    return f'<p class="small source-line">How we know: {esc(text)}</p>'


def legend_row(svg, label):
    return f'<div class="legend-row">{svg}<span>{esc(label)}</span></div>'


def legend_block(data):
    """Key for every line, fill and badge colour used on the plan drawings."""
    plot = ('<svg viewBox="0 0 10 6" width="10mm" height="6mm">'
            '<rect x="0.6" y="0.6" width="8.8" height="4.8" fill="#FBF7EE" stroke="#A8432A" stroke-width="1"/></svg>')
    house = ('<svg viewBox="0 0 10 6" width="10mm" height="6mm">'
             '<rect x="0.6" y="0.6" width="8.8" height="4.8" fill="#EBD3C8" stroke="#20262B" stroke-width="1"/></svg>')
    neighbour = ('<svg viewBox="0 0 10 6" width="10mm" height="6mm">'
                 '<rect x="0.6" y="0.6" width="8.8" height="4.8" fill="#DEDDD6" stroke="#5A6468" stroke-width="0.7"/></svg>')
    road = ('<svg viewBox="0 0 10 6" width="10mm" height="6mm">'
            '<rect x="0.6" y="1.8" width="8.8" height="2.4" fill="#F1F2F0" stroke="#5A6468" stroke-width="0.5"/></svg>')
    def badge(colour):
        return ('<svg viewBox="0 0 10 6" width="10mm" height="6mm">'
                f'<circle cx="5" cy="3" r="2.4" fill="{colour}"/></svg>')
    if data["book"]["public"]:
        neighbour_label = "Neighbouring buildings (invented for this example)"
    elif data["geometry"].get("neighbours"):
        neighbour_label = "Mapped neighbouring buildings"
    else:
        neighbour_label = "Neighbouring buildings (none mapped)"
    rows = [
        legend_row(plot, "Plot boundary, drawn in red"),
        legend_row(house, "Planned house" if data["geometry"].get("house") else "Planned house (none drawn)"),
        legend_row(neighbour, neighbour_label),
        legend_row(road, "Road beside the plot"),
        legend_row(badge("#A8432A"), "Page 9: tight limits (red dot)"),
        legend_row(badge("#4F7048"), "Page 9: what helps (green dot)"),
        legend_row(badge("#23677F"), "Page 9: rain and water (blue dot)"),
        legend_row(badge("#B97A0E"), "Page 9: low east and west sun (ochre dot)"),
    ]
    return (col_heading("What the drawings mean")
            + '<div class="legend">' + "".join(rows) + '</div>'
            + '<p class="small">North is up on every plan. The bar under each plan shows metres at the printed scale.</p>')


def pages(data):
    v = data["values"]
    survey = data["survey"]
    measured_note = measured_sentence(data)
    public = bool(data["book"]["public"])
    invented = bool(data["book"].get("invented_plot"))
    wind_dir = direction(data, "wind_prevailing")
    ground_source = source_text(source_by_id(data, "ground_height"))
    roads = ", ".join(ROAD_WORDS.get(side, side) for side in data["geometry"]["road_sides"])
    east_min = v.get("gap_east_min_m", {}).get("value")
    west_min = v.get("gap_west_min_m", {}).get("value")
    front_min = v.get("gap_front_min_m", {}).get("value")
    back_min = v.get("gap_back_min_m", {}).get("value")
    pages_out = []

    # Page 1
    helps = []
    if value(data, "plot_width_m") and value(data, "plot_depth_m"):
        helps.append((f"The plot is {value(data,'plot_width_m')} wide and {value(data,'plot_depth_m')} long at most.",
                      v["plot_width_m"]["mark"]))
    if value(data, "gap_front_min_m"):
        helps.append((f"The deepest open space is at the front, on the road side: {value(data,'gap_front_min_m')}.",
                      v["gap_front_min_m"]["mark"]))
    if wind_dir:
        helps.append((f"The wind record points to a breeze mostly from the {wind_dir}.", v["wind_prevailing"]["mark"]))
    limits = []
    if east_min == 0:
        limits.append(("The planned house touches the east edge: no gap at all.", v["gap_east_min_m"]["mark"]))
    elif value(data, "gap_east_min_m"):
        limits.append((f"The east gap is {value(data,'gap_east_min_m')} at its tightest.", v["gap_east_min_m"]["mark"]))
    else:
        limits.append(("East gap: not known from the available data.", "not_known"))
    if value(data, "gap_west_min_m") and value(data, "gap_back_min_m"):
        limits.append((f"The west gap is {value(data,'gap_west_min_m')} to {value(data,'gap_west_max_m')} "
                       f"and the back gap {value(data,'gap_back_min_m')} to {value(data,'gap_back_max_m')}.",
                       v["gap_west_min_m"]["mark"]))
    else:
        limits.append(("Side and back gaps were not measured. Measure them before you plan a layout.", "assumed"))
    if value(data, "noon_lowest_deg"):
        limits.append(("Low sun reaches the east and west sides in every month.", "worked_out"))
    else:
        limits.append(("Sun heights: not known from the available data.", "not_known"))
    questions = [
        ("Has this plot, or the street, ever flooded? How high?", "not_known"),
        ("How deep is the water below ground?", "not_known"),
        ("What are the true ground levels?", "not_known"),
        ("Which way is true north on site?", "not_known"),
    ]
    body = (
        '<h1 class="page-title cover">Your plot at a glance</h1>'
        f'<div class="cover-grid"><div>{drawing(drawings.page_1(data))}</div><div>'
        f'<p class="lead">{esc(data["copy"]["page_1_lead"])}</p>'
        f'<p class="status">{esc(data["copy"]["page_1_status"])}</p>'
        f'{col_heading("What helps")}<ul>{"".join(bullet(t,m) for t,m in helps[:3])}</ul>'
        f'{col_heading("What limits you")}<ul>{"".join(bullet(t,m) for t,m in limits[:3])}</ul>'
        f'{col_heading("Find out first")}<ul>{"".join(bullet(t,m) for t,m in questions[:4])}</ul>'
        '</div></div>'
    )
    pages_out.append(page(data, 1, body))

    # Page 2
    body = (
        '<h1 class="page-title">How to read this book</h1>'
        '<p class="lead">Each page answers one question. The answer comes first, then a drawing, then what it means for the design.</p>'
        + ('<p class="lead">The marks show what they would mean on a real plot. Nobody measured this one.</p>'
           if invented else '')
        + two_col(
            col_heading("Every finding carries a mark")
            + '<ul>'
            + bullet("Measured. Somebody measured it on site. The book says who, when and with what.", "measured")
            + bullet("Worked out. Calculated from measurements or from public data.", "worked_out")
            + bullet("Assumed. A stand-in, so that we could draw. Replace it.", "assumed")
            + bullet("Not known. Nobody has checked yet. We do not guess.", "not_known")
            + '</ul>'
            + legend_block(data),
            col_heading("Six questions")
            + '<ol><li>What is around the plot? Page 3</li><li>What size and shape is it? Page 4</li>'
            '<li>Is the ground level? Page 5</li><li>Where will the water go? Page 6</li>'
            '<li>Where does the sun hit? Page 7</li><li>Where does the air come from? Page 8</li></ol>'
            + col_heading("Then")
            + '<ul><li>Everything on one plan. Page 9</li><li>What to do about it. Page 10</li>'
            '<li>What to check before you spend. Page 11</li>'
            '<li>Where the information came from. Page 12</li></ul>'
        )
    )
    pages_out.append(page(data, 2, body))

    # Page 3
    cover = value(data, "context_coverage_pct")
    has_neighbours = bool(data["geometry"].get("neighbours"))
    if public:
        context_lead = "Neighbouring buildings are invented for this example. They show how close houses can stand, not what really stands here."
        found = [
            ("Neighbouring buildings are invented for this example.", "assumed"),
            ("Heights, uses and walls of the invented neighbours: not known.", "not_known"),
        ]
        context_source = "Neighbouring buildings are invented for this example. No building map was used."
    elif has_neighbours:
        small_plot = (v.get("plot_area_m2", {}).get("value") or 0) < 500
        context_lead = ("Houses stand close on most sides. Expect to be overlooked, and expect neighbours to block some sun and some wind."
                        if small_plot else
                        "Mapped building outlines are drawn on the plan. Check what stands on each side before you place the house.")
        found = [
            (f"Mapped buildings cover about {cover} of the land within 250 m." if cover else
             "Mapped building outlines are drawn on the plan.", "worked_out"),
            ("The map shows building outlines only. It does not show heights, uses or walls.", "not_known"),
            ("Map outlines can sit a little off their true place. Trust the tape near the plot.", "worked_out"),
        ]
        context_source = "Building outlines: Google Open Buildings, May 2023. Outlines are found by computer from aerial pictures."
    else:
        context_lead = "No building map was used. Walk the street and sketch what stands on each side."
        found = [
            ("No building map was used for this plot.", "not_known"),
            ("What stands on each side: not known until you walk the street.", "not_known"),
        ]
        context_source = "No building map was used."
    body = (
        '<h1 class="page-title">What is around the plot?</h1>'
        f'<p class="lead">{esc(context_lead)}</p>'
        + drawing(drawings.page_3(data))
        + two_col(
            col_heading("What we found") + "<ul>" + "".join(bullet(t, m) for t, m in found) + "</ul>",
            col_heading("What it means for the design")
            + '<ul><li>Put main windows where they look at the front space or an inner court, not straight into a neighbour.</li>'
            '<li>Check what stands across the narrow sides before you draw a wall there.</li></ul>'
        )
        + source_line(context_source)
    )
    pages_out.append(page(data, 3, body))

    # Page 4
    found_4 = []
    if value(data, "plot_area_m2"):
        found_4.append(bullet(f"Plot area {value(data,'plot_area_m2')}.", v["plot_area_m2"]["mark"]))
    if value(data, "footprint_area_m2"):
        found_4.append(bullet(
            f"Planned house: {value(data,'footprint_w')} by {value(data,'footprint_d')}, "
            f"{value(data,'footprint_area_m2')} on the ground, {value(data,'footprint_coverage_pct')} of the plot.",
            v["footprint_area_m2"]["mark"]))
    if front_min is not None and west_min is not None and back_min is not None and east_min is not None:
        found_4.append(bullet(
            f"Front {value(data,'gap_front_min_m')}. West {value(data,'gap_west_min_m')} to {value(data,'gap_west_max_m')}. "
            f"Back {value(data,'gap_back_min_m')} to {value(data,'gap_back_max_m')}. East {value(data,'gap_east_min_m')}.",
            v["gap_west_min_m"]["mark"]))
    else:
        found_4.append(bullet("Gaps were not measured. Map estimates cannot tell you whether a tight plan fits.", "assumed"))
    east_advice = ("With no gap on the east, keep that wall solid until the boundary and the rules are checked."
                   if east_min == 0 else
                   f"The east gap is {value(data,'gap_east_min_m')}. Keep a clear route there until the rules are checked."
                   if value(data, "gap_east_min_m") else
                   "Check the true gaps on every side before you fix the walls.")
    area_lead = (f"{value(data,'plot_area_m2').capitalize()}. "
                 + (f"The planned house covers {value(data,'footprint_coverage_pct')} of it."
                    if value(data, "footprint_coverage_pct") else "No planned house is drawn yet."))
    body = (
        '<h1 class="page-title">What size and shape is it?</h1>'
        f'<p class="lead">{esc(area_lead)}</p>'
        + drawing(drawings.page_4(data))
        + two_col(
            col_heading("What we found") + "<ul>" + "".join(found_4) + "</ul>",
            col_heading("What it means for the design")
            + '<ul><li>Fix the narrowest gap first. A gap is only as useful as its tightest point.</li>'
            + f'<li>{esc(east_advice)}</li>'
            + bullet("Ask the planning office what gaps are required. This book does not state legal limits.", "not_known")
            + "</ul>"
        )
        + source_line(measured_note)
    )
    pages_out.append(page(data, 4, body))

    # Page 5
    fall_item = v["plot_fall_m"]
    fall = value(data, "plot_fall_m") if fall_item.get("mark") != "assumed" else ""
    flow_word = direction(data, "flow_direction")
    if fall:
        fall_lead = (f"Probably not quite. A public terrain map suggests the ground falls by {fall} across the plot"
                     + (f", mostly toward the {flow_word}" if flow_word else "")
                     + ". Nobody has measured it on site.")
    elif flow_word:
        fall_lead = (f"Ground levels are not measured. An indicative map suggests the ground falls mostly toward the "
                     f"{flow_word}. Measure spot levels at the four corners before fixing the floor height.")
    else:
        fall_lead = "We have no height information for this plot. Measure levels at the four corners, the road edge and the middle."
    found_5 = []
    if fall:
        found_5.append(bullet(f"The map suggests a drop of {fall} over the length of the plot.", fall_item["mark"]))
        if (v.get("plot_area_m2", {}).get("value") or 0) < 900:
            found_5.append(bullet("The map reads one height for every 30 m square. The whole plot is smaller than one square.",
                                  fall_item["mark"]))
    elif flow_word:
        found_5.append(bullet("Indicative map only. No ground levels were measured on this plot.", "assumed"))
    else:
        found_5.append(bullet("Ground height: not known from the available data.", "not_known"))
    found_5.append(bullet("True spot levels on the plot.", "not_known"))
    body = (
        '<h1 class="page-title">Is the ground level?</h1>'
        f'<p class="lead">{esc(fall_lead)}</p>'
        + drawing(drawings.page_5(data))
        + two_col(
            col_heading("What we found") + "<ul>" + "".join(found_5) + "</ul>",
            col_heading("What it means for the design")
            + '<ul><li>Do not fix the floor height yet.</li>'
            '<li>Draw the house so that it could sit on one level or step once toward the low side.</li>'
            '<li>Measure levels at the four corners, the road edge and the middle before drawing foundations.</li></ul>'
        )
        + source_line("Ground height: " + ground_source)
    )
    pages_out.append(page(data, 5, body))

    # Page 6
    flow = direction(data, "flow_direction")
    if front_min is not None and west_min is not None and east_min is not None:
        water_lead = ("Rain that falls here has to leave through narrow side gaps. "
                      "Whether the street floods is the most important thing we do not know.")
    else:
        water_lead = ("Gap widths are not yet measured, so the path for rain is not yet known. "
                      "Whether the street floods is the most important thing we do not know.")
    found_6 = []
    if flow:
        found_6.append(bullet(f"The height map leans towards the {flow} of the plot, so rain may collect there.",
                              v["flow_direction"]["mark"]))
    else:
        found_6.append(bullet("Direction of rain flow: not known from the available data.", "not_known"))
    found_6 += [
        bullet("Highest flood mark on nearby walls.", "not_known"),
        bullet("Depth of water below ground.", "not_known"),
        bullet("Where the street drain is, and whether it runs.", "not_known"),
    ]
    body = (
        '<h1 class="page-title">Where will the water go?</h1>'
        f'<p class="lead">{esc(water_lead)}</p>'
        + drawing(drawings.page_6(data))
        + two_col(
            col_heading("What we found") + "<ul>" + "".join(found_6) + "</ul>",
            col_heading("What it means for the design")
            + '<ul><li>Keep a clear path for rain from the back of the plot to the drain.</li>'
            '<li>Do not plan a basement, soakaway or septic position until water depth is checked.</li>'
            '<li>Ask three neighbours how high the water has come, and measure the mark.</li></ul>'
        )
        + source_line("Direction only, from the same ground height map. This is not a flood study.")
    )
    pages_out.append(page(data, 6, body))

    # Page 7
    found_7 = []
    if value(data, "noon_lowest_deg"):
        found_7 += [
            bullet(f"Noon sun is high all year. At its lowest, on 21 December, it still climbs to {value(data,'noon_lowest_deg')}.",
                   v["noon_lowest_deg"]["mark"]),
            bullet("At 3 in the afternoon on 21 December it is at 45 degrees, in the south-west.", "worked_out"),
            bullet("The sun passes to the north of overhead from early April to early September.", "worked_out"),
        ]
    else:
        found_7.append(bullet("Sun heights: not known from the available data.", "not_known"))
    found_7.append(bullet("How much the neighbours shade the plot, until their heights are counted.", "not_known"))
    body = (
        '<h1 class="page-title">Where does the sun hit?</h1>'
        '<p class="lead">At noon the sun is almost overhead. The hard heat comes low from the east in the morning and low from the west in the afternoon.</p>'
        + drawing(drawings.page_7(data))
        + two_col(
            col_heading("What we found") + "<ul>" + "".join(found_7) + "</ul>",
            col_heading("What it means for the design")
            + '<ul><li>Put big windows on the north and south sides. Shade them with a roof overhang.</li>'
            '<li>Keep west windows few and small, with side fins or a deep frame.</li>'
            '<li>Put stairs, stores and bathrooms on the west side to take the heat.</li></ul>'
        )
        + source_line("Sun positions calculated for the plot. Window advice: Building Energy Efficiency Guideline for Nigeria, 2016.")
    )
    pages_out.append(page(data, 7, body))

    # Page 8
    travel = wind_travel_word(data)
    air_lead = (f"Mostly from the {wind_dir}, blowing toward the {travel}. Air must get in low on one side and out on the other."
                if wind_dir and travel else
                f"Mostly from the {wind_dir}. Air must get in low on one side and out on the other."
                if wind_dir else
                "The main wind direction is not known from the available data.")
    found_8 = []
    if wind_dir:
        found_8.append(bullet(f"Main direction: {wind_dir}, in a weather model from 2015 to 2025.",
                              v["wind_prevailing"]["mark"]))
    else:
        found_8.append(bullet("Main wind direction: not known.", "not_known"))
    if value(data, "wind_mean_kmh"):
        found_8.append(bullet(f"Average speed {value(data,'wind_mean_kmh')} at 10 m above open ground. Between houses it will be much less.",
                              v["wind_mean_kmh"]["mark"]))
    found_8.append(bullet("Dry-season dust wind from the north-east: the model does not show it as the main wind. Ask locally.",
                          "not_known"))
    wind_advice = ("The west side is both the breezy side and the hot side. Use small shaded openings there that open fully, not large glass."
                   if wind_dir in ("SW", "south-west", "W", "west") else
                   "Use small shaded openings on the hot sides and keep a clear path through the plot.")
    east_air_advice = ("The east edge has no gap, so use the front, or a small court, as the way out."
                       if east_min == 0 else
                       f"The east gap is {value(data,'gap_east_min_m')}. Use it, or the front, as the way out."
                       if value(data, "gap_east_min_m") else
                       "Check the true gaps on both sides before you place the outlets.")
    body = (
        '<h1 class="page-title">Where does the air come from?</h1>'
        f'<p class="lead">{esc(air_lead)}</p>'
        + drawing(drawings.page_8(data))
        + two_col(
            col_heading("What we found") + "<ul>" + "".join(found_8) + "</ul>",
            col_heading("What it means for the design")
            + '<ul><li>Give each main room openings on two sides.</li>'
            + f'<li>{esc(wind_advice)}</li>'
            + f'<li>{esc(east_air_advice)}</li></ul>'
        )
        + source_line("Weather data by Open-Meteo.com (CC BY 4.0). A model for a wide area, not a reading on the plot.")
    )
    pages_out.append(page(data, 8, body))

    # Page 9
    half = (len(data["issues"]) + 1) // 2
    left_items = "".join(f"<li>{esc(issue['n'])}. {esc(issue['found'])}</li>" for issue in data["issues"][:half])
    right_items = "".join(f"<li>{esc(issue['n'])}. {esc(issue['found'])}</li>" for issue in data["issues"][half:])
    page_9_scale = drawings.choose_scale(data, 178, 188, pad_x=18, pad_y=18)
    body = (
        '<h1 class="page-title">Everything on one plan</h1>'
        f'<p class="lead">{len(data["issues"])} {"thing" if len(data["issues"]) == 1 else "things"} to carry into the first sketch. Each number sits where the issue is. The next page says what to do about it.</p>'
        + drawing(drawings.page_9(data))
        + f'<p class="small">{esc(roads)}. 1:{page_9_scale}, print at 100%.</p>'
        + col_heading("On the plan")
        + two_col(f'<ul>{left_items}</ul>', f'<ul>{right_items}</ul>')
    )
    pages_out.append(page(data, 9, body, compact=True))

    # Page 10
    rows = "".join(
        f'<tr><td>{esc(issue["n"])}</td><td>{esc(issue["found"])} {mark(issue["mark"])}</td>'
        f'<td>{esc(issue["move"])}</td><td>{esc(issue["check"])}</td></tr>'
        for issue in data["issues"]
    )
    body = (
        '<h1 class="page-title">What to do about it</h1>'
        '<p class="lead">Every limit has a move. These are starting points for a talk with an architect, not instructions to a builder.</p>'
        '<table><thead><tr><th>No.</th><th>What we found</th><th>What to do</th><th>Check first</th></tr></thead>'
        f'<tbody>{rows}</tbody></table>'
    )
    pages_out.append(page(data, 10, body))

    # Page 11
    rows = "".join(
        f'<tr><td>{esc(c["who"])}</td><td>{esc(c["what"])}</td><td>{esc(c["how"])}</td><td></td></tr>'
        for c in data["checks"]
    )
    body = (
        '<h1 class="page-title">What to check before you spend</h1>'
        '<p class="lead">You can do the first five yourself in one visit. The last three need a professional. Write the answers here and bring this page to the first meeting.</p>'
        '<table><thead><tr><th>Who</th><th>What</th><th>How</th><th>Your answer</th></tr></thead>'
        f'<tbody>{rows}</tbody></table>'
    )
    pages_out.append(page(data, 11, body))

    # Page 12
    src_rows = "".join(f'<tr><td>{esc(s["plain_name"])}</td><td>{esc(source_text(s))}</td></tr>'
                       for s in data["sources"])
    prepared_by = str(data["book"].get("prepared_by") or "").strip()
    issue_line = ""
    if prepared_by and prepared_by.lower() != "not recorded":
        issue_line = f'<p class="small">Prepared by {esc(prepared_by)}. '
    else:
        issue_line = '<p class="small">'
    issue_line += f'Issued {esc(data["book"]["issued"])}. Version {esc(data["book"]["version"])}.</p>'
    body = (
        '<h1 class="page-title">Where this came from</h1>'
        '<p class="lead">This is a first look, made before a survey. It is not a land survey, title check, flood study, soil report, planning approval or building design.</p>'
        + two_col(
            col_heading("Words used here")
            + '<ul><li>Boundary: the legal edge of the plot. Only a survey can fix it.</li>'
            '<li>Water table: the level below which the ground is full of water.</li>'
            '<li>Spot level: the measured height of one point on the ground.</li>'
            '<li>Overhang: the part of a roof that sticks out past the wall.</li></ul>',
            issue_line
            + (f'<p class="small">{esc(data["context_conflict_note"])}</p>' if data.get("context_conflict_note") else "")
        )
        + '<table><thead><tr><th>What</th><th>Source</th></tr></thead>'
        + f'<tbody>{src_rows}</tbody></table>'
    )
    pages_out.append(page(data, 12, body))
    return pages_out


def build_book(data, pdf_path):
    """Write the 12-page HTML and print it to A4 PDF with Chrome headless."""
    html_path = os.path.join(HERE, "_book.html")
    document = (
        '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
        '<title>Preliminary Site Assessment</title>'
        '<link rel="stylesheet" href="style.css"></head><body>'
        + "\n".join(pages(data))
        + '</body></html>'
    )
    with open(html_path, "w", encoding="utf-8") as handle:
        handle.write(document)
    cmd = [
        find_browser(), "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
        "--no-first-run", f"--print-to-pdf={os.path.abspath(pdf_path)}",
        "file:///" + html_path.replace("\\", "/"),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return pdf_path

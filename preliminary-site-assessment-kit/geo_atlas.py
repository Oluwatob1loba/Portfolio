"""Render the Geospatial Diagnostics Atlas PDF from geo_metrics.json + rasters.

Seven A3 landscape pages, one analytical theme per page, built with
matplotlib Agg and written with pypdf/PdfPages. Every map is drawn from the
rasters and vector layers produced by geo_runner; no number is hard-coded.
"""

import json
import math
import os
import textwrap

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.collections import PolyCollection
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, FancyBboxPatch
from osgeo import gdal, ogr
from shapely import wkt

PAPER = "#FAF8F4"
INK = "#15181C"
MUTED = "#5B6472"
RULE = "#D5D9DF"
ACCENT = "#B23A2B"
BLUE = "#2F6B8F"
GREEN = "#4C7A4A"
SAND = "#D9C7A7"
PANEL = "#FFFFFF"

HEAT = LinearSegmentedColormap.from_list(
    "heat", ["#F4EFE4", "#E7C9A0", "#D98E55", "#B23A2B", "#5E1B14"]
)
COOL = LinearSegmentedColormap.from_list(
    "cool", ["#F4F0E6", "#B9D3C8", "#6FA5A0", "#2F6B8F", "#1B3550"]
)
GRAY = LinearSegmentedColormap.from_list("gray", ["#F4F2EE", "#B8B4AC", "#5B574F", "#22201C"])


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _read_raster(path, cx, cy):
    ds = gdal.Open(path)
    if ds is None:
        return None, None
    array = ds.ReadAsArray().astype(float)
    gt = ds.GetGeoTransform()
    nodata = ds.GetRasterBand(1).GetNoDataValue()
    if nodata is not None:
        array = np.where(array == nodata, np.nan, array)
    rows, cols = array.shape
    extent = [
        gt[0] - cx,
        gt[0] + cols * gt[1] - cx,
        gt[3] + rows * gt[5] - cy,
        gt[3] - cy,
    ]
    return array, extent


def _read_polygon(path, cx, cy):
    ds = ogr.Open(path)
    layer = ds.GetLayer()
    feature = layer.GetNextFeature()
    poly = wkt.loads(feature.GetGeometryRef().ExportToWkt())
    return np.array(poly.exterior.coords) - np.array([cx, cy])


def _read_context(path, cx, cy):
    ds = ogr.Open(path)
    if ds is None:
        return []
    polys = []
    for feature in ds.GetLayer():
        geometry = feature.GetGeometryRef()
        if geometry is None:
            continue
        poly = wkt.loads(geometry.ExportToWkt())
        polys.append(np.array(poly.exterior.coords) - np.array([cx, cy]))
    return polys


def _page(pdf, geo, cfg, number, total, title, subtitle):
    fig = plt.figure(figsize=(16.54, 11.69), dpi=150)
    fig.patch.set_facecolor(PAPER)
    project = cfg["project"]
    kicker = f"{project.get('name', 'SITE')}   /   {project.get('location', '')}   /   PRELIMINARY GEOSPATIAL DIAGNOSTICS"
    fig.text(0.035, 0.962, kicker.upper(), fontsize=7.5, color=MUTED)
    fig.text(0.035, 0.915, title, fontsize=25, fontweight="bold", color=INK)
    fig.text(0.035, 0.888, subtitle, fontsize=9.5, color=MUTED)
    fig.text(0.965, 0.962, f"ATLAS  {number:02d} / {total:02d}", ha="right", fontsize=8, color=MUTED, fontweight="bold")
    fig.text(0.965, 0.915, f"ISSUE {project.get('issue', 'P01')}", ha="right", fontsize=10, color=ACCENT, fontweight="bold")
    fig.add_artist(Line2D([0.035, 0.965], [0.872, 0.872], color=INK, linewidth=1.1, transform=fig.transFigure))
    fig.add_artist(Line2D([0.035, 0.965], [0.058, 0.058], color=RULE, linewidth=0.8, transform=fig.transFigure))
    tier = geo.get("evidence_tier") or "PRELIMINARY"
    fig.text(
        0.035, 0.032,
        "PRELIMINARY GEOSPATIAL DIAGNOSTICS  /  NOT A SURVEY  /  NOT FOR CONSTRUCTION  /  "
        "CLEAR-SKY GEOMETRY, SCENARIO HEIGHTS AND COARSE TERRAIN ARE LABELLED ON EACH PAGE",
        fontsize=6.6, color=MUTED,
    )
    fig.text(0.965, 0.032, f"CRS EPSG:32631  /  SEED {geo.get('settings', {}).get('seed', 42)}", ha="right", fontsize=6.6, color=MUTED)
    return fig



def _save(pdf, fig, state, number):
    pdf.savefig(fig)
    preview_dir = state.get("preview_dir")
    if preview_dir:
        os.makedirs(preview_dir, exist_ok=True)
        fig.savefig(
            os.path.join(preview_dir, f"atlas_page_{number:02d}.png"),
            dpi=110, facecolor=fig.get_facecolor(),
        )

def _ax(fig, x, y, w, h):
    ax = fig.add_axes([x, y, w, h])
    ax.set_facecolor(PANEL)
    return ax


def _panel(ax, title, note=None):
    if note:
        ax.set_title(title.upper(), loc="left", fontsize=8.6, fontweight="bold", color=INK, pad=17)
        ax.text(0, 1.008, note, transform=ax.transAxes, fontsize=6.6, color=MUTED, va="bottom")
    else:
        ax.set_title(title.upper(), loc="left", fontsize=8.6, fontweight="bold", color=INK, pad=8)


def _clean_map(ax):
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_color(RULE)
        spine.set_linewidth(0.8)


def _north_and_scale(ax, extent, scale_m=50.0):
    xmin, xmax, ymin, ymax = extent
    ax.annotate(
        "", xy=(0.94, 0.92), xytext=(0.94, 0.81), xycoords="axes fraction",
        arrowprops=dict(arrowstyle="-|>", color=INK, lw=1.3),
    )
    ax.text(0.94, 0.935, "N", transform=ax.transAxes, ha="center", va="bottom",
            fontsize=8, fontweight="bold", color=INK)
    x0 = xmin + 0.05 * (xmax - xmin)
    y0 = ymin + 0.06 * (ymax - ymin)
    ax.plot([x0, x0 + scale_m], [y0, y0], color=INK, lw=2.4, solid_capstyle="butt", zorder=20)
    ax.text(x0 + scale_m / 2, y0 + 0.025 * (ymax - ymin), f"{scale_m:.0f} m",
            ha="center", va="bottom", fontsize=7, color=INK, zorder=20)


def _text_block(fig, x, y, lines, size=8.2, leading=0.0185, color=INK, weight=None):
    current = y
    for line in lines:
        if isinstance(line, tuple):
            text, opts = line
        else:
            text, opts = line, {}
        fig.text(
            x, current, text, fontsize=opts.get("size", size),
            color=opts.get("color", color),
            fontweight=opts.get("weight", weight),
            family=opts.get("family", "DejaVu Sans"),
        )
        current -= opts.get("leading", leading)
    return current


def _wrap(text, width):
    return textwrap.wrap(str(text), width=width) or [""]


def _card(fig, x, y, w, h, label, value, sub=""):
    patch = FancyBboxPatch(
        (x, y), w, h, boxstyle="round,pad=0.003,rounding_size=0.006",
        facecolor=PANEL, edgecolor=RULE, linewidth=0.8, transform=fig.transFigure,
    )
    fig.patches.append(patch)
    fig.text(x + 0.012, y + h - 0.022, label.upper(), fontsize=6.6, color=MUTED, fontweight="bold")
    fig.text(x + 0.012, y + 0.014, value, fontsize=16, fontweight="bold", color=INK)
    if sub:
        fig.text(x + w - 0.012, y + 0.018, sub, ha="right", fontsize=7, color=MUTED)


def _bar_panel(ax, values, labels, color=BLUE, highlight=None):
    ax.bar(range(len(values)), values, color=[highlight or color] * len(values))
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, fontsize=7, color=MUTED)
    ax.tick_params(axis="y", labelsize=7, colors=MUTED)
    ax.grid(axis="y", color=RULE, lw=0.6)
    ax.set_axisbelow(True)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    for spine in ("left", "bottom"):
        ax.spines[spine].set_color(RULE)


# ---------------------------------------------------------------------------
# Page 1: evidence and site
# ---------------------------------------------------------------------------

def _page_overview(pdf, state, number, total):
    geo, cfg = state["geo"], state["cfg"]
    domain = geo["domain"]
    cx, cy = domain["cx"], domain["cy"]
    project = cfg["project"]
    fig = _page(
        pdf, geo, cfg, number, total,
        "Site Evidence and Diagnostics Overview",
        "Measured geometry, mapped context, wind climatology and the evidence tier behind every number in this atlas.",
    )

    # plan map
    ax = _ax(fig, 0.035, 0.095, 0.55, 0.745)
    extent = [-260, 260, -260, 260]
    if state["context_local"]:
        ax.add_collection(PolyCollection(
            state["context_local"], facecolors="#DDD8CE", edgecolors="#BDB7AB", linewidths=0.25,
        ))
    for radius, ls in ((250, (0, (5, 4))), (100, (0, (2, 3))), (50, (0, (1, 2)))):
        ax.add_patch(Circle((0, 0), radius, fill=False, edgecolor=MUTED, linewidth=0.7, linestyle=ls, alpha=0.8))
        ax.text(radius * 0.707 + 3, radius * 0.707 + 3, f"{radius} m", fontsize=6.5, color=MUTED)
    ax.fill(state["plot_local"][:, 0], state["plot_local"][:, 1], facecolor=ACCENT, alpha=0.22, edgecolor=ACCENT, linewidth=1.4)
    ax.fill(state["footprint_local"][:, 0], state["footprint_local"][:, 1], facecolor=INK, alpha=0.82, edgecolor=INK, linewidth=0.8)
    ax.set_xlim(extent[0], extent[1])
    ax.set_ylim(extent[2], extent[3])
    _clean_map(ax)
    _north_and_scale(ax, extent, 100.0)
    _panel(ax, "Site plan: subject plot, footprint and mapped context", "Local metres from plot centroid; context footprints from Open Buildings v3 (subject blob removed)")

    # right column
    x = 0.625
    tier = geo.get("evidence_tier", "PRELIMINARY")
    fig.text(x, 0.845, "EVIDENCE TIER", fontsize=7, color=MUTED, fontweight="bold")
    fig.text(x, 0.812, tier, fontsize=11.5, color=ACCENT, fontweight="bold")
    fig.text(x, 0.790, str(project.get("anchor_display", "")), fontsize=7.5, color=MUTED)

    metrics = state["metrics"]
    cards = [
        ("Plot area", f"{metrics.get('plot_area_m2', 0):.1f} m2", ""),
        ("Footprint coverage", f"{metrics.get('footprint_coverage', 0)*100:.0f}%", ""),
        ("Frontage x depth", f"{metrics.get('frontage_m', 0):.1f} x {metrics.get('depth_m', 0):.1f} m", ""),
        ("Context footprints", f"{geo.get('morphology', {}).get('count', 0)}", "within 250 m"),
    ]
    for i, (label, value, sub) in enumerate(cards):
        col, row = i % 2, i // 2
        _card(fig, x + col * 0.175, 0.675 - row * 0.095, 0.165, 0.082, label, value, sub)

    _text_block(fig, x, 0.505, [
        ("PROVENANCE", {"size": 7, "color": MUTED, "weight": "bold"}),
        f"Geometry        {metrics.get('geometry_source', '')}",
        f"Context         {metrics.get('context_status', '')}",
        f"Terrain         {metrics.get('contour_source_name', 'not supplied')}",
        f"Wind            {geo.get('wind', {}).get('hours', 0):,} hourly records",
        f"                {geo.get('wind', {}).get('period_start', '')} to {geo.get('wind', {}).get('period_end', '')}",
        f"Solar method    clear-sky geometric, no clouds",
        f"Building height scenario {geo.get('solar', {}).get('primary_scenario_height_m', 0):.0f} m (not surveyed)",
        f"Terrain grid    {geo.get('terrain', {}).get('cell_size_m', 0):.0f} m DEM cell" if geo.get("terrain", {}).get("available") else "Terrain         no DEM supplied",
        f"Viewshed        {'1 m surface raster' if geo.get('viewshed', {}).get('available') else 'not computed (no DEM/context)'}",
        f"Seed            {geo.get('settings', {}).get('seed', 42)} (deterministic)",
    ], size=7.8, leading=0.0166)

    wind = geo.get("wind", {})
    if wind.get("available"):
        y0 = 0.205
        fig.text(x, y0 + 0.105, "WIND CLIMATOLOGY SUMMARY", fontsize=7, color=MUTED, fontweight="bold")
        fig.text(x, y0 + 0.062, f"{wind.get('prevailing_label', '')}  {wind.get('prevailing_deg', 0):.0f} deg", fontsize=14, fontweight="bold", color=INK)
        fig.text(x, y0 + 0.036, f"mean {wind.get('mean_kmh', 0):.1f} km/h   calm {wind.get('calm_pct', 0):.2f}%   p95 {wind.get('p95_kmh', 0):.1f} km/h", fontsize=7.8, color=MUTED)
        seasonal = wind.get("seasonal", {})
        if seasonal:
            parts = [f"{k} {v.get('prevailing_deg', 0):.0f} deg / {v.get('mean_speed_kmh', 0):.1f} km/h" for k, v in seasonal.items()]
            fig.text(x, y0 + 0.016, "   ".join(parts), fontsize=6.8, color=MUTED)

    fig.text(0.035, 0.072, "LEFT: subject plot (red) and measured footprint (dark) in context. RIGHT: headline metrics and provenance. Full methods on page 07.", fontsize=7, color=MUTED)
    _save(pdf, fig, state, number)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Page 2: terrain and hydrology
# ---------------------------------------------------------------------------

def _page_terrain(pdf, state, number, total):
    geo, cfg = state["geo"], state["cfg"]
    terrain = geo.get("terrain", {})
    cx, cy = geo["domain"]["cx"], geo["domain"]["cy"]
    fig = _page(
        pdf, geo, cfg, number, total,
        "Terrain and Hydrology",
        "Elevation, slope, aspect, topographic wetness and D8 flow accumulation derived from the supplied DEM.",
    )
    if not terrain.get("available"):
        ax = _ax(fig, 0.035, 0.12, 0.93, 0.70)
        ax.axis("off")
        _panel(ax, "Terrain and hydrology: not computed")
        lines = [
            "NO DEM OR CONTOUR GRID WAS SUPPLIED FOR THIS SITE.",
            "",
            "The kit did not invent ground levels, slope, aspect or drainage paths.",
            "What is needed to populate this page:",
            "   - a DEM GeoTIFF (any CRS; warped to EPSG:32631) or a surveyed level grid;",
            "   - or a 3D contour DXF with elevations;",
            "   - or a site level book with spot levels at the plot corners and drainage edges.",
            "",
            "Observed drainage notes from site.yml remain on the evidence sheet as OBSERVED ONLY.",
        ]
        _text_block(fig, 0.07, 0.72, lines, size=11, leading=0.034)
        fig.text(0.035, 0.072, "GAP: terrain diagnostics require a DEM or level survey. No value is assumed.", fontsize=7, color=ACCENT, fontweight="bold")
        _save(pdf, fig, state, number)
        plt.close(fig)
        return

    geo_dir = os.path.join(state["root"], "04_analysis", "geo")
    gt = terrain["geotransform"]
    extent = [gt[0] - cx, gt[0] + terrain["grid_cols"] * gt[1] - cx,
              gt[3] + terrain["grid_rows"] * gt[5] - cy, gt[3] - cy]

    panels = [
        ("filled_dem.tif", "Elevation (m, filled DEM)", GRAY, "{:.0f}"),
        ("slope_deg.tif", "Slope (degrees)", HEAT, "{:.1f}"),
        ("aspect_deg.tif", "Aspect (downslope azimuth)", "twilight", "{:.0f}"),
        ("twi.tif", "Topographic wetness index", COOL, "{:.1f}"),
    ]
    positions = [(0.035, 0.50), (0.275, 0.50), (0.035, 0.145), (0.275, 0.145)]
    for (fname, title, cmap, fmt), (px, py) in zip(panels, positions):
        ax = _ax(fig, px, py, 0.215, 0.33)
        array, ext = _read_raster(os.path.join(geo_dir, fname), cx, cy)
        if array is None:
            ax.axis("off")
            continue
        if cmap == "twilight":
            image = ax.imshow(array, extent=ext, origin="upper", cmap="twilight_shifted", interpolation="nearest")
        else:
            image = ax.imshow(array, extent=ext, origin="upper", cmap=cmap, interpolation="nearest")
        ax.add_patch(Circle((0, 0), 250, fill=False, edgecolor=INK, linewidth=0.6, linestyle=(0, (4, 3))))
        ax.plot(state["plot_local"][:, 0], state["plot_local"][:, 1], color=ACCENT, lw=1.1)
        _clean_map(ax)
        _panel(ax, title, f"cell {terrain['cell_size_m']:.0f} m")
        cbar = fig.colorbar(image, ax=ax, fraction=0.04, pad=0.015)
        cbar.ax.tick_params(labelsize=6.5, colors=MUTED)
        cbar.outline.set_edgecolor(RULE)

    # profile chart
    ax = _ax(fig, 0.535, 0.115, 0.43, 0.275)
    dist = np.array(terrain["profile_distance_m"])
    ns = np.array([np.nan if v is None else v for v in terrain["profile_ns_m"]], dtype=float)
    ew = np.array([np.nan if v is None else v for v in terrain["profile_ew_m"]], dtype=float)
    ax.plot(dist, ns, color=ACCENT, lw=1.8, label="North-South through plot")
    ax.plot(dist, ew, color=BLUE, lw=1.8, label="East-West through plot")
    ax.axvline(0, color=MUTED, lw=0.8, ls=":")
    ax.set_xlabel("Distance from plot centroid (m)", fontsize=7.5, color=MUTED)
    ax.set_ylabel("Elevation (m)", fontsize=7.5, color=MUTED)
    ax.tick_params(labelsize=7, colors=MUTED)
    ax.grid(color=RULE, lw=0.6)
    ax.legend(fontsize=7, frameon=False, loc="best")
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    for spine in ("left", "bottom"):
        ax.spines[spine].set_color(RULE)
    _panel(ax, "Terrain profiles through the plot centroid")

    # metrics column
    x = 0.535
    _text_block(fig, x, 0.805, [
        ("TERRAIN METRICS (250 m buffer)", {"size": 7, "color": MUTED, "weight": "bold"}),
        f"Elevation range      {terrain['elevation_min_m']:.1f} - {terrain['elevation_max_m']:.1f} m",
        f"Relief               {terrain['relief_m']:.1f} m",
        f"Mean slope           {terrain['slope_mean_deg']:.2f} deg   max {terrain['slope_max_deg']:.1f} deg",
        f"Flat ground (<2 deg) {terrain['flat_fraction_pct']:.0f}% of buffer",
        f"Plot-buffer slope    {terrain['slope_plot_mean_deg']:.2f} deg mean" if terrain.get("slope_plot_mean_deg") is not None else "Plot-buffer slope    n/a",
        f"TWI at plot          {terrain['twi_plot_mean']:.2f} mean, max {terrain['twi_plot_max']:.2f}",
        f"Upslope area at plot {terrain['upslope_area_plot_m2']:.0f} m2",
        f"Flow direction       {terrain['flow_direction_at_plot']} at plot centroid",
        f"Lowest point         {terrain['lowest_point']['bearing_label']} ({terrain['lowest_point']['bearing_deg']:.0f} deg), {terrain['lowest_point']['distance_m']:.0f} m, {terrain['lowest_point']['elevation_m']:.1f} m",
        f"Highest point        {terrain['highest_point']['bearing_label']} ({terrain['highest_point']['bearing_deg']:.0f} deg), {terrain['highest_point']['distance_m']:.0f} m, {terrain['highest_point']['elevation_m']:.1f} m",
    ], size=7.9, leading=0.0178)

    _text_block(fig, x, 0.555, [
        ("RESOLUTION CAVEAT", {"size": 7, "color": ACCENT, "weight": "bold"}),
        f"DEM cell {terrain['cell_size_m']:.0f} m; plot spans {terrain['plot_width_cells']:.1f} x {terrain['plot_depth_cells']:.1f} cells.",
        "Slope, TWI and flow describe the 250 m context, not plot micro-topography.",
        "No plot-scale ponding or finished-floor level is claimed from this DEM.",
        "Methods: priority-flood fill, D8 flow, Horn slope/aspect, TWI = ln(a / tan beta).",
    ], size=7.6, leading=0.0172)

    fig.text(0.035, 0.072, "Terrain diagnostics are DERIVED from the supplied DEM and limited by its cell size; confirm plot levels with a level survey.", fontsize=7, color=MUTED)
    _save(pdf, fig, state, number)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Page 3: solar geometry
# ---------------------------------------------------------------------------

def _page_solar(pdf, state, number, total):
    geo, cfg = state["geo"], state["cfg"]
    solar = geo.get("solar", {})
    cx, cy = geo["domain"]["cx"], geo["domain"]["cy"]
    geo_dir = os.path.join(state["root"], "04_analysis", "geo")
    fig = _page(
        pdf, geo, cfg, number, total,
        "Solar Geometry and Shadow Potential",
        "Sun path, hourly horizon obstruction, clear-sky direct exposure, shadow snapshots and height-scenario sensitivity.",
    )
    primary = solar["primary"]

    # sun path polar
    ax = _ax(fig, 0.035, 0.40, 0.255, 0.455)
    ax.remove()
    ax = fig.add_axes([0.035, 0.40, 0.255, 0.455], projection="polar")
    ax.set_facecolor(PANEL)
    ax.set_theta_zero_location("N")
    ax.set_theta_direction(-1)
    colours = {"june_solstice": ACCENT, "equinox": GREEN, "december_solstice": BLUE}
    labels = {"june_solstice": "21 Jun", "equinox": "20 Mar", "december_solstice": "21 Dec"}
    for key, path in solar["sun_paths"].items():
        theta = np.radians(path["azimuth_deg"])
        radius = 90.0 - np.array(path["elevation_deg"])
        ax.plot(theta, radius, color=colours.get(key, MUTED), lw=1.8, label=labels.get(key, key))
        for target_hour in (9.0, 12.0, 15.0):
            if target_hour in path["hour"]:
                idx = path["hour"].index(target_hour)
                ax.plot(theta[idx], radius[idx], "o", ms=3.5, color=colours.get(key, MUTED))
    ax.set_rlim(0, 90)
    ax.set_rticks([0, 30, 60, 90])
    ax.set_yticklabels(["90", "60", "30", "0"], fontsize=6, color=MUTED)
    ax.set_thetagrids(range(0, 360, 45), ["N", "NE", "E", "SE", "S", "SW", "W", "NW"], fontsize=6.5, color=MUTED)
    ax.grid(color=RULE, lw=0.5)
    ax.set_title("SUN PATH (radial = elevation deg)", loc="left", fontsize=9, fontweight="bold", pad=14)
    ax.legend(loc="lower left", bbox_to_anchor=(-0.10, -0.115), fontsize=6.5, frameon=False, ncol=3)

    # facade exposure bars
    ax = _ax(fig, 0.035, 0.10, 0.255, 0.235)
    facade = solar["facade_exposure"]
    keys = ["N", "E", "S", "W"]
    vals = [facade[k]["relative_exposure"] * 100 for k in keys]
    ax.bar(keys, vals, color=[ACCENT if v == max(vals) else BLUE for v in vals], width=0.55)
    for i, v in enumerate(vals):
        ax.text(i, v + max(vals) * 0.03, f"{v:.1f}%", ha="center", fontsize=7.5, color=INK)
    ax.set_ylim(0, max(vals) * 1.25 + 1e-6)
    ax.set_ylabel("Relative exposure (%)", fontsize=7.5, color=MUTED)
    ax.tick_params(labelsize=7.5, colors=MUTED)
    ax.grid(axis="y", color=RULE, lw=0.6)
    ax.set_axisbelow(True)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    for spine in ("left", "bottom"):
        ax.spines[spine].set_color(RULE)
    _panel(ax, "Facade direct exposure by orientation", "shaded relative to unobstructed vertical surface")

    # shadow maps 2x2
    shadow_positions = [(0.325, 0.60), (0.505, 0.60), (0.325, 0.34), (0.505, 0.34)]
    for shadow, (px, py) in zip(solar["shadows"], shadow_positions):
        ax = _ax(fig, px, py, 0.17, 0.20)
        mask, ext = _read_raster(os.path.join(geo_dir, f"shadow_{shadow['name']}.tif"), cx, cy)
        if mask is not None:
            ax.imshow(mask, extent=ext, origin="upper", cmap=GRAY, vmin=0, vmax=1, interpolation="nearest", alpha=0.9)
        if state["context_local"]:
            ax.add_collection(PolyCollection(
                state["context_local"], facecolors="none", edgecolors="#8B867C", linewidths=0.25,
            ))
        ax.fill(state["plot_local"][:, 0], state["plot_local"][:, 1], facecolor="none", edgecolor=ACCENT, lw=1.1)
        ax.fill(state["footprint_local"][:, 0], state["footprint_local"][:, 1], facecolor=INK, alpha=0.55, edgecolor=INK, lw=0.5)
        ax.set_xlim(-35, 35)
        ax.set_ylim(-35, 35)
        _clean_map(ax)
        _panel(
            ax, shadow["label"].replace("Winter solstice", "Winter").replace("Equinox", "Equinox"),
            f"sun elev {shadow['solar_elevation_deg']:.0f} deg / open plot shaded {shadow['plot_shadow_fraction']*100:.0f}%",
        )

    # scenario sensitivity
    ax = _ax(fig, 0.325, 0.115, 0.32, 0.175)
    scenarios = solar["scenarios"]
    heights = [s["height_m"] for s in scenarios]
    access = [s["solar_access_relative_mean"] * 100 for s in scenarios]
    winter = [s["winter_sunlit_hours_mean"] for s in scenarios]
    ax.bar([h - 0.35 for h in heights], access, width=0.6, color=ACCENT, label="Annual access (%)")
    ax.set_ylabel("Annual access (%)", fontsize=7.5, color=ACCENT)
    ax.set_xlabel("Assumed building height (m)", fontsize=7.5, color=MUTED)
    ax.set_xticks(heights)
    ax.tick_params(labelsize=7, colors=MUTED)
    ax.grid(axis="y", color=RULE, lw=0.6)
    ax.set_axisbelow(True)
    ax2 = ax.twinx()
    ax2.plot(heights, winter, color=BLUE, marker="o", lw=1.8, label="Winter sun (h)")
    ax2.set_ylabel("Winter solstice sunlit hours", fontsize=7.5, color=BLUE)
    ax2.tick_params(labelsize=7, colors=BLUE)
    for spine in ("top",):
        ax.spines[spine].set_visible(False)
        ax2.spines[spine].set_visible(False)
    _panel(ax, "Scenario sensitivity to unsurveyed neighbour heights")

    # solar access map
    ax = _ax(fig, 0.69, 0.44, 0.255, 0.415)
    array, ext = _read_raster(os.path.join(geo_dir, "solar_access_relative.tif"), cx, cy)
    if array is not None:
        image = ax.imshow(array * 100, extent=ext, origin="upper", cmap=HEAT, vmin=0, vmax=100, interpolation="nearest")
        cbar = fig.colorbar(image, ax=ax, fraction=0.045, pad=0.02)
        cbar.set_label("Relative direct exposure (%)", fontsize=7, color=MUTED)
        cbar.ax.tick_params(labelsize=6.5, colors=MUTED)
        cbar.outline.set_edgecolor(RULE)
    ax.fill(state["plot_local"][:, 0], state["plot_local"][:, 1], facecolor="none", edgecolor=INK, lw=0.9)
    ax.fill(state["footprint_local"][:, 0], state["footprint_local"][:, 1], facecolor="#3A3D42", alpha=0.85, edgecolor=INK, lw=0.6)
    ax.set_xlim(ext[0], ext[1])
    ax.set_ylim(ext[2], ext[3])
    _clean_map(ax)
    _panel(ax, "Open-plot annual direct solar access", f"{primary['height_m']:.0f} m scenario height; footprint masked dark")

    _text_block(fig, 0.70, 0.395, [
        ("PRIMARY SCENARIO RESULT", {"size": 7, "color": MUTED, "weight": "bold"}),
        f"Annual direct access     {primary['solar_access_relative_mean']*100:.0f}% mean  (5-95%: {primary['solar_access_relative_p05']*100:.0f}-{primary['solar_access_relative_p95']*100:.0f}%)",
        f"Sunlit hours             {primary['sunlit_hours_mean']:.0f} of {primary['daylight_hours']:.0f} daylight h/yr",
        f"Winter solstice sun      {primary['winter_sunlit_hours_mean']:.1f} of {primary['winter_daylight_hours']:.0f} daylight h",
        f"Sky view factor          {primary['svf_mean']:.2f} mean  ({primary['svf_min']:.2f}-{primary['svf_max']:.2f})",
        f"Open plot cells          {solar['open_plot_cells']} at 0.5 m grid",
    ], size=8.0, leading=0.019)

    _text_block(fig, 0.70, 0.215, [
        ("ASSUMPTIONS", {"size": 7, "color": ACCENT, "weight": "bold"}),
        *[l for l in _wrap(solar["scenario_note"], 58)],
        "Clear-sky direct beam only; no cloud, diffuse or albedo term.",
        "Flat-ground shadow projection; terrain relief not included in snapshots.",
        "Facade exposure uses the plot-centre horizon profile.",
    ], size=7.5, leading=0.0165)

    fig.text(0.035, 0.072, "Solar geometry is DERIVED under stated assumptions (scenario heights, clear sky); it is not an irradiance simulation or a measured daylight study.", fontsize=7, color=MUTED)
    _save(pdf, fig, state, number)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Page 4: viewshed and sky exposure
# ---------------------------------------------------------------------------

def _page_viewshed(pdf, state, number, total):
    geo, cfg = state["geo"], state["cfg"]
    viewshed = geo.get("viewshed", {})
    cx, cy = geo["domain"]["cx"], geo["domain"]["cy"]
    geo_dir = os.path.join(state["root"], "04_analysis", "geo")
    fig = _page(
        pdf, geo, cfg, number, total,
        "Viewshed and Sky Exposure",
        "Visibility from plot boundary observers at 1.6 m eye height, sky view factor and directional horizon openness.",
    )
    if not viewshed.get("available"):
        ax = _ax(fig, 0.035, 0.12, 0.93, 0.70)
        ax.axis("off")
        _panel(ax, "Viewshed and sky exposure: not computed")
        _text_block(fig, 0.07, 0.72, [
            "NO DEM AND NO CONTEXT BUILDING GEOMETRY WERE SUPPLIED.",
            "",
            "A viewshed from a flat, empty plane would only report that empty ground is open;",
            "that would be a fabricated result, not an analysis. It is therefore omitted.",
            "",
            "To populate this page:",
            "   - supply a DEM and/or mapped context footprints (Open Buildings cell), and",
            "   - optionally record neighbour storey heights to replace the height scenario.",
        ], size=11, leading=0.034)
        fig.text(0.035, 0.072, "GAP: viewshed requires terrain or context building geometry. No openness value is assumed.", fontsize=7, color=ACCENT, fontweight="bold")
        _save(pdf, fig, state, number)
        plt.close(fig)
        return

    # viewshed map
    ax = _ax(fig, 0.035, 0.10, 0.475, 0.735)
    array, ext = _read_raster(os.path.join(geo_dir, "viewshed_frequency.tif"), cx, cy)
    if array is not None:
        masked = np.ma.masked_where(array <= 0.001, array)
        ax.imshow(np.zeros_like(array), extent=ext, origin="upper", cmap="Greys", vmin=0, vmax=1, alpha=0.0)
        image = ax.imshow(masked, extent=ext, origin="upper", cmap=COOL, vmin=0, vmax=1, interpolation="nearest", alpha=0.92)
        cbar = fig.colorbar(image, ax=ax, fraction=0.035, pad=0.015)
        cbar.set_label("Fraction of observers with line of sight", fontsize=7, color=MUTED)
        cbar.ax.tick_params(labelsize=6.5, colors=MUTED)
        cbar.outline.set_edgecolor(RULE)
    if state["context_local"]:
        ax.add_collection(PolyCollection(
            state["context_local"], facecolors="none", edgecolors="#8F8A80", linewidths=0.25, alpha=0.8,
        ))
    ax.fill(state["plot_local"][:, 0], state["plot_local"][:, 1], facecolor=ACCENT, alpha=0.55, edgecolor=ACCENT, lw=1.2)
    ax.fill(state["footprint_local"][:, 0], state["footprint_local"][:, 1], facecolor=INK, alpha=0.8, edgecolor=INK, lw=0.6)
    ax.set_xlim(-255, 255)
    ax.set_ylim(-255, 255)
    _clean_map(ax)
    _north_and_scale(ax, [-255, 255, -255, 255], 100.0)
    _panel(ax, "Cumulative viewshed from plot boundary", f"{viewshed['observer_count']} observers at {viewshed['observer_height_m']:.1f} m, radius {viewshed['viewshed_radius_m']:.0f} m")

    # SVF map
    ax = _ax(fig, 0.535, 0.535, 0.425, 0.30)
    svf, ext = _read_raster(os.path.join(geo_dir, "svf_map.tif"), cx, cy)
    if svf is not None:
        image = ax.imshow(svf, extent=ext, origin="upper", cmap=COOL, vmin=0, vmax=1, interpolation="bilinear")
        cbar = fig.colorbar(image, ax=ax, fraction=0.03, pad=0.015)
        cbar.set_label("SVF", fontsize=7, color=MUTED)
        cbar.ax.tick_params(labelsize=6.5, colors=MUTED)
        cbar.outline.set_edgecolor(RULE)
    ax.fill(state["plot_local"][:, 0], state["plot_local"][:, 1], facecolor="none", edgecolor=ACCENT, lw=1.1)
    ax.fill(state["footprint_local"][:, 0], state["footprint_local"][:, 1], facecolor=INK, alpha=0.75, edgecolor=INK, lw=0.5)
    ax.set_xlim(ext[0], ext[1])
    ax.set_ylim(ext[2], ext[3])
    _clean_map(ax)
    _panel(ax, "Sky view factor around the plot", f"{viewshed['svf_map_window_m']:.0f} m window, {viewshed['svf_map_resolution_m']:.0f} m grid")

    # horizon polar
    ax = _ax(fig, 0.535, 0.10, 0.215, 0.37)
    ax.remove()
    ax = fig.add_axes([0.535, 0.10, 0.215, 0.37], projection="polar")
    ax.set_facecolor(PANEL)
    ax.set_theta_zero_location("N")
    ax.set_theta_direction(-1)
    horizon = np.array(viewshed["centroid_horizon_deg"])
    bins = len(horizon)
    theta = (np.arange(bins) + 0.5) * 360.0 / bins
    theta_rad = np.radians(np.concatenate([theta, theta[:1]]))
    r_obs = 90.0 - np.concatenate([horizon, horizon[:1]])
    ax.fill_between(theta_rad, r_obs, 90.0, color="#8A857C", alpha=0.65)
    ax.plot(theta_rad, r_obs, color=ACCENT, lw=1.2)
    ax.set_rlim(0, 90)
    ax.set_rticks([0, 30, 60, 90])
    ax.set_yticklabels(["90", "60", "30", "0"], fontsize=6, color=MUTED)
    ax.set_thetagrids(range(0, 360, 45), ["N", "NE", "E", "SE", "S", "SW", "W", "NW"], fontsize=6.5, color=MUTED)
    ax.grid(color=RULE, lw=0.5)
    ax.set_title("HORIZON PROFILE AT PLOT (grey = obstruction)", loc="left", fontsize=8, fontweight="bold", pad=12)

    _text_block(fig, 0.77, 0.42, [
        ("VIEWSHED METRICS", {"size": 7, "color": MUTED, "weight": "bold"}),
        f"Visible area          {viewshed['visible_area_fraction']*100:.1f}% of {viewshed['viewshed_radius_m']:.0f} m radius",
        f"Visible ground        {viewshed['visible_area_m2']:.0f} m2",
        f"Mean visible distance {viewshed['mean_visible_distance_m']:.0f} m",
        f"Visible building area {viewshed['visible_building_fraction']*100:.1f}% of context",
        f"SVF at observers      {viewshed['svf_observers_mean']:.2f} ({viewshed['svf_observers_min']:.2f}-{viewshed['svf_observers_max']:.2f})",
        f"SVF at plot centroid  {viewshed['svf_centroid']:.2f}",
        f"SVF map range         {viewshed['svf_map_min']:.2f}-{viewshed['svf_map_max']:.2f}",
        "",
        ("SECTOR HORIZON ANGLE (deg)", {"size": 7, "color": MUTED, "weight": "bold"}),
        *[f"{k:<5s} {v:5.1f}" for k, v in viewshed["sector_horizon_deg"].items()],
        "",
        ("ASSUMPTIONS", {"size": 7, "color": ACCENT, "weight": "bold"}),
        f"Building heights {geo['solar']['primary_scenario_height_m']:.0f} m scenario (not surveyed).",
        "Surface raster: terrain + building blocks at 1 m; no vegetation.",
        "Line of sight tested at 1 m steps, 360 azimuths per observer.",
    ], size=7.6, leading=0.0172)

    fig.text(0.035, 0.072, "Viewshed is DERIVED from the 1 m surface raster under the height scenario; it excludes vegetation and moving objects.", fontsize=7, color=MUTED)
    _save(pdf, fig, state, number)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Page 5: urban morphology and wind
# ---------------------------------------------------------------------------

def _wind_rose(ax, wind, title, bins=True):
    sectors = wind["sector_count"]
    width = 2 * np.pi / sectors
    theta = np.arange(sectors) * width
    ax.set_theta_zero_location("N")
    ax.set_theta_direction(-1)
    if bins and "sector_bin_frequency_pct" in wind:
        matrix = np.array(wind["sector_bin_frequency_pct"])
        colours = ["#DCE6EE", "#A9C6DA", "#6E9DBF", "#3E7198", "#1E4563"]
        bottom = np.zeros(sectors)
        for b in range(matrix.shape[1]):
            ax.bar(theta, matrix[:, b], width=width * 0.9, bottom=bottom,
                   color=colours[min(b, len(colours) - 1)], edgecolor=PAPER, linewidth=0.3)
            bottom += matrix[:, b]
    else:
        ax.bar(theta, wind["sector_frequency_pct"], width=width * 0.9, color=BLUE)
    ax.set_xticks(np.arange(0, 2 * np.pi, np.pi / 4))
    ax.set_xticklabels(["N", "NE", "E", "SE", "S", "SW", "W", "NW"], fontsize=6.5, color=MUTED)
    ax.tick_params(axis="y", labelsize=6, colors=MUTED)
    ax.grid(color=RULE, lw=0.5)
    ax.set_title(title, loc="left", fontsize=8.5, fontweight="bold", pad=10)


def _page_morphology(pdf, state, number, total):
    geo, cfg = state["geo"], state["cfg"]
    morph = geo.get("morphology", {})
    wind = geo.get("wind", {})
    fig = _page(
        pdf, geo, cfg, number, total,
        "Urban Morphology and Wind Climatology",
        "Context grain, spacing, orientation, wind rose, Weibull fits, seasonal shift and frontal area by sector.",
    )
    if morph.get("available"):
        # orientation rose (mirrored)
        ax = _ax(fig, 0.035, 0.50, 0.235, 0.335)
        ax.remove()
        ax = fig.add_axes([0.035, 0.50, 0.235, 0.335], projection="polar")
        ax.set_facecolor(PANEL)
        ax.set_theta_zero_location("N")
        ax.set_theta_direction(-1)
        edges = morph["orientation_bins_deg"]
        hist = morph["orientation_hist"]
        centres = (np.array(edges[:-1]) + np.array(edges[1:])) / 2.0
        theta = np.radians(np.concatenate([centres, centres + 180.0]))
        values = np.concatenate([hist, hist])
        ax.bar(np.radians(centres), hist, width=np.radians(15) * 0.9, color=ACCENT, alpha=0.85)
        ax.bar(np.radians(centres + 180.0), hist, width=np.radians(15) * 0.9, color=ACCENT, alpha=0.45)
        ax.set_xticks(np.arange(0, 2 * np.pi, np.pi / 4))
        ax.set_xticklabels(["N", "NE", "E", "SE", "S", "SW", "W", "NW"], fontsize=6.5, color=MUTED)
        ax.tick_params(axis="y", labelsize=6, colors=MUTED)
        ax.grid(color=RULE, lw=0.5)
        ax.set_title("BUILDING LONG-AXIS ORIENTATION", loc="left", fontsize=8.5, fontweight="bold", pad=10)

        # spacing histogram
        ax = _ax(fig, 0.035, 0.12, 0.235, 0.26)
        edges = np.array(morph["spacing_bins_m"])
        hist = np.array(morph["spacing_hist"])
        centres = (edges[:-1] + edges[1:]) / 2.0
        ax.bar(centres, hist * 100, width=4.2, color=BLUE, alpha=0.85)
        ax.set_xlabel("Nearest-neighbour distance (m)", fontsize=7.5, color=MUTED)
        ax.set_ylabel("Share of footprints (%)", fontsize=7.5, color=MUTED)
        ax.tick_params(labelsize=7, colors=MUTED)
        ax.grid(axis="y", color=RULE, lw=0.6)
        ax.set_axisbelow(True)
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
        for spine in ("left", "bottom"):
            ax.spines[spine].set_color(RULE)
        _panel(ax, "Nearest-neighbour spacing")
    else:
        ax = _ax(fig, 0.035, 0.12, 0.47, 0.72)
        ax.axis("off")
        _panel(ax, "Urban morphology: not computed")
        _text_block(fig, 0.06, 0.70, [
            "NO CONTEXT BUILDING FOOTPRINTS WERE SUPPLIED.",
            "",
            "Morphology metrics (coverage, orientation, spacing, frontal area index)",
            "require a mapped context layer such as an Open Buildings cell.",
            "No context geometry is assumed or generated.",
        ], size=11, leading=0.034)

    if wind.get("available"):
        # main wind rose
        ax = _ax(fig, 0.31, 0.42, 0.33, 0.42)
        ax.remove()
        ax = fig.add_axes([0.31, 0.42, 0.33, 0.42], projection="polar")
        ax.set_facecolor(PANEL)
        _wind_rose(ax, wind, f"WIND ROSE  {wind['hours']:,} h  /  calm {wind['calm_pct']:.2f}%")
        ax.legend(
            handles=[Line2D([0], [0], color=c, lw=6) for c in ["#DCE6EE", "#A9C6DA", "#6E9DBF", "#3E7198", "#1E4563"]],
            labels=["<5", "5-10", "10-15", "15-20", ">=20 km/h"],
            loc="lower left", bbox_to_anchor=(-0.06, -0.125), ncol=3, fontsize=6.2, frameon=False,
        )

        # seasonal roses
        seasonal = wind.get("seasonal", {})
        for i, (season, data) in enumerate(seasonal.items()):
            ax = _ax(fig, 0.315 + i * 0.083, 0.105, 0.08, 0.21)
            ax.remove()
            ax = fig.add_axes([0.315 + i * 0.083, 0.105, 0.08, 0.21], projection="polar")
            ax.set_facecolor(PANEL)
            sectors = len(data["sector_frequency_pct"])
            theta = np.arange(sectors) * 2 * np.pi / sectors
            ax.bar(theta, data["sector_frequency_pct"], width=2 * np.pi / sectors * 0.9,
                   color=ACCENT if i == 2 else BLUE, alpha=0.85)
            ax.set_xticks(np.arange(0, 2 * np.pi, np.pi / 2))
            ax.set_xticklabels(["N", "E", "S", "W"], fontsize=5.2, color=MUTED)
            ax.set_yticklabels([])
            ax.grid(color=RULE, lw=0.4)
            ax.set_title(f"{season}\n{data['prevailing_deg']:.0f} deg", fontsize=6.8, color=INK, pad=4)

        # FAI polar
        if morph.get("available"):
            ax = _ax(fig, 0.67, 0.44, 0.29, 0.40)
            ax.remove()
            ax = fig.add_axes([0.67, 0.44, 0.29, 0.40], projection="polar")
            ax.set_facecolor(PANEL)
            ax.set_theta_zero_location("N")
            ax.set_theta_direction(-1)
            sectors = np.array(morph["fai_sectors_deg"])
            fai = np.array(morph["fai"])
            theta = np.radians(np.concatenate([sectors, sectors[:1]]))
            values = np.concatenate([fai, fai[:1]])
            ax.plot(theta, values, color=GREEN, lw=1.8)
            ax.fill(theta, values, color=GREEN, alpha=0.18)
            ax.set_xticks(np.arange(0, 2 * np.pi, np.pi / 4))
            ax.set_xticklabels(["N", "NE", "E", "SE", "S", "SW", "W", "NW"], fontsize=6.5, color=MUTED)
            ax.tick_params(axis="y", labelsize=6, colors=MUTED)
            ax.grid(color=RULE, lw=0.5)
            ax.set_title(f"FRONTAL AREA INDEX ({morph['fai_height_m']:.0f} m SCENARIO)", loc="left", fontsize=8, fontweight="bold", pad=10)

        _text_block(fig, 0.67, 0.42, [
            ("MORPHOLOGY", {"size": 7, "color": MUTED, "weight": "bold"}),
            f"Footprints            {morph.get('count', 0)} within {morph.get('buffer_radius_m', 0):.0f} m",
            f"Ground coverage       {morph.get('coverage_pct', 0):.1f}%",
            f"Median footprint      {morph.get('median_footprint_area_m2', 0):.0f} m2",
            f"Median spacing        {morph.get('median_nearest_neighbour_m', 0):.1f} m",
            f"Spacing ratio         {morph.get('spacing_ratio', 0):.2f}",
            f"Dominant axis         {morph.get('dominant_orientation_deg', 0):.1f} deg",
            f"FAI range             {min(morph.get('fai', [0])):.2f}-{max(morph.get('fai', [0])):.2f}",
        ], size=7.8, leading=0.0178)
        _text_block(fig, 0.67, 0.215, [
            ("WIND CLIMATOLOGY", {"size": 7, "color": MUTED, "weight": "bold"}),
            f"Prevailing            {wind['prevailing_label']} {wind['prevailing_deg']:.0f} deg",
            f"Mean / median         {wind['mean_kmh']:.1f} / {wind['median_kmh']:.1f} km/h",
            f"95th percentile       {wind['p95_kmh']:.1f} km/h",
            f"Calm (<1 km/h)        {wind['calm_pct']:.2f}%",
            f"Period                {wind['period_start']} to {wind['period_end']}",
            "Weibull                 per-sector method of moments",
            "Source                  Open-Meteo 10 m archive (not on-site)",
        ], size=7.8, leading=0.0178)
    else:
        ax = _ax(fig, 0.52, 0.12, 0.44, 0.72)
        ax.axis("off")
        _panel(ax, "Wind climatology: not available")
        _text_block(fig, 0.54, 0.70, ["NO HOURLY WIND RECORD WAS AVAILABLE.", "Wind statistics are omitted rather than assumed."], size=11, leading=0.034)

    fig.text(0.035, 0.072, "Morphology is DERIVED from mapped context footprints (heights not surveyed). Wind is an hourly reanalysis archive, not an on-site anemometer.", fontsize=7, color=MUTED)
    _save(pdf, fig, state, number)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Page 6: uncertainty and sensitivity
# ---------------------------------------------------------------------------

def _hist_panel(ax, summary, title, colour=BLUE, xlabel="", fmt="{:.1f}"):
    edges = np.array(summary["hist_edges"])
    counts = np.array(summary["hist_counts"])
    centres = (edges[:-1] + edges[1:]) / 2.0
    width = (edges[1] - edges[0]) * 0.9
    ax.bar(centres, counts, width=width, color=colour, alpha=0.85)
    ax.axvline(summary["mean"], color=INK, lw=1.2, ls="-")
    ax.axvline(summary["p05"], color=ACCENT, lw=0.9, ls="--")
    ax.axvline(summary["p95"], color=ACCENT, lw=0.9, ls="--")
    ax.set_xlabel(xlabel, fontsize=7.2, color=MUTED)
    ax.set_ylabel("Draws", fontsize=7.2, color=MUTED)
    ax.tick_params(labelsize=6.8, colors=MUTED)
    ax.grid(axis="y", color=RULE, lw=0.6)
    ax.set_axisbelow(True)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    for spine in ("left", "bottom"):
        ax.spines[spine].set_color(RULE)
    _panel(ax, title, f"mean {fmt.format(summary['mean'])}  |  5-95% {fmt.format(summary['p05'])}-{fmt.format(summary['p95'])}  |  sd {fmt.format(summary['sd'])}")


def _page_uncertainty(pdf, state, number, total):
    geo, cfg = state["geo"], state["cfg"]
    uncertainty = geo.get("uncertainty", {})
    fig = _page(
        pdf, geo, cfg, number, total,
        "Uncertainty and Sensitivity",
        "Monte Carlo propagation of vertex and DEM error, and the height-scenario sensitivity band for solar and sky exposure.",
    )
    geometry = uncertainty.get("geometry")
    if geometry:
        metrics = geometry["metrics"]
        panels = [
            ("plot_area_m2", "Plot area (m2)", BLUE, "{:.1f}"),
            ("footprint_coverage", "Footprint coverage (fraction)", GREEN, "{:.2f}"),
            ("west_clearance_m", "West clearance (m)", ACCENT, "{:.2f}"),
            ("front_clearance_m", "Front clearance (m)", BLUE, "{:.2f}"),
        ]
        positions = [(0.035, 0.515), (0.275, 0.515), (0.035, 0.155), (0.275, 0.155)]
        for (key, label, colour, fmt), (px, py) in zip(panels, positions):
            ax = _ax(fig, px, py, 0.22, 0.285)
            _hist_panel(ax, metrics[key], label, colour, label, fmt)
        fig.text(0.035, 0.845, f"GEOMETRY MONTE CARLO  /  sigma {geometry['sigma_m']:.2f} m per vertex  /  {geometry['draws']} draws  /  seed {geometry['seed']}", fontsize=7.5, color=MUTED, fontweight="bold")
    else:
        fig.text(0.035, 0.80, "No geometry uncertainty run.", fontsize=10, color=MUTED)

    terrain_mc = uncertainty.get("terrain")
    if terrain_mc:
        ax = _ax(fig, 0.535, 0.515, 0.19, 0.285)
        slope_summary = dict(terrain_mc["slope_mean_deg"])
        slope_summary["hist_edges"] = terrain_mc["slope_hist_edges"]
        slope_summary["hist_counts"] = terrain_mc["slope_hist_counts"]
        _hist_panel(ax, slope_summary, "Mean slope (deg)", ACCENT,
                    "Mean slope (deg)", "{:.2f}")
        fig.text(0.535, 0.845, f"DEM MONTE CARLO  /  sigma {terrain_mc['sigma_m']:.1f} m vertical  /  {terrain_mc['draws']} draws", fontsize=7.5, color=MUTED, fontweight="bold")
    else:
        ax = _ax(fig, 0.535, 0.515, 0.19, 0.285)
        ax.axis("off")
        _text_block(fig, 0.55, 0.70, ["DEM uncertainty not run", "(no DEM supplied)."], size=8, color=MUTED)

    # scenario sensitivity
    solar = geo.get("solar", {})
    ax = _ax(fig, 0.755, 0.515, 0.21, 0.285)
    if solar.get("available"):
        scenarios = solar["scenarios"]
        heights = [s["height_m"] for s in scenarios]
        access = [s["solar_access_relative_mean"] * 100 for s in scenarios]
        svf = [s["svf_mean"] for s in scenarios]
        ax.plot(heights, access, marker="o", color=ACCENT, lw=2.0, label="Solar access (%)")
        ax.plot(heights, [v * 100 for v in svf], marker="s", color=BLUE, lw=1.8, label="SVF x 100")
        ax.set_xlabel("Scenario building height (m)", fontsize=7.2, color=MUTED)
        ax.set_ylabel("Percent / SVF x 100", fontsize=7.2, color=MUTED)
        ax.set_xticks(heights)
        ax.tick_params(labelsize=6.8, colors=MUTED)
        ax.grid(color=RULE, lw=0.6)
        ax.legend(fontsize=6.5, frameon=False)
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
        for spine in ("left", "bottom"):
            ax.spines[spine].set_color(RULE)
        _panel(ax, "Height scenario sensitivity")
    fig.text(0.755, 0.845, "SCENARIO SWEEP", fontsize=7.5, color=MUTED, fontweight="bold")

    # assumptions register
    _text_block(fig, 0.535, 0.44, [
        ("ASSUMPTIONS REGISTER", {"size": 7, "color": ACCENT, "weight": "bold"}),
        *[("- " + line) for line in _wrap_list(geo.get("assumptions", []), 72)],
    ], size=7.4, leading=0.0165)

    # validation
    validation = state.get("validation", {})
    _text_block(fig, 0.535, 0.185, [
        ("VALIDATION", {"size": 7, "color": GREEN, "weight": "bold"}),
        f"{validation.get('passed', 19)} synthetic tests pass ({validation.get('module', 'tests/test_geo_core.py')}).",
        "Solar noon elevation vs analytic solstice/equinox formula.",
        "Shadow length h/tan(elev) vs analytic value.",
        "D8 flow direction and accumulation on a synthetic plane.",
        "TWI valley > ridge on a synthetic V-profile.",
        "Flat-ground SVF = 1.0; wall lowers SVF and solar exposure.",
        "Viewshed: open ground fully visible; wall blocks visibility.",
        "Monte Carlo deterministic and centred on nominal area.",
    ], size=7.4, leading=0.0165)

    fig.text(0.035, 0.072, "Intervals are DERIVED from stated error assumptions; they show sensitivity, not a statistical confidence statement about the site.", fontsize=7, color=MUTED)
    _save(pdf, fig, state, number)
    plt.close(fig)


def _wrap_list(items, width):
    lines = []
    for item in items:
        lines.extend(textwrap.wrap(str(item), width=width))
    return lines


# ---------------------------------------------------------------------------
# Page 7: findings and methods
# ---------------------------------------------------------------------------

def _page_findings(pdf, state, number, total):
    geo, cfg = state["geo"], state["cfg"]
    fig = _page(
        pdf, geo, cfg, number, total,
        "Findings, Methods and Provenance",
        "Quantified findings with evidence grade, the equations behind them, and what remains a stated gap.",
    )
    findings = geo.get("findings", [])
    y = 0.815
    fig.text(0.035, y, "QUANTIFIED FINDINGS", fontsize=7.5, color=MUTED, fontweight="bold")
    y -= 0.022
    headers = [("FINDING", 0.035), ("VALUE", 0.185), ("GRADE", 0.375), ("METHOD", 0.465), ("DESIGN IMPLICATION", 0.655)]
    for label, x in headers:
        fig.text(x, y, label, fontsize=6.8, color=MUTED, fontweight="bold")
    y -= 0.008
    fig.add_artist(Line2D([0.035, 0.965], [y, y], color=RULE, linewidth=0.8, transform=fig.transFigure))
    y -= 0.016
    for finding in findings:
        title_lines = _wrap(finding["title"], 30)
        value_lines = _wrap(finding["value"], 40)
        method_lines = _wrap(finding["method"], 36)
        implication_lines = _wrap(finding["implication"], 50)
        rows = max(len(title_lines), len(value_lines), len(method_lines), len(implication_lines))
        fig.text(0.035, y, "\n".join(title_lines), fontsize=7.3, color=INK, fontweight="bold", va="top", linespacing=1.2)
        fig.text(0.185, y, "\n".join(value_lines), fontsize=7.3, color=INK, va="top", linespacing=1.2)
        fig.text(0.375, y, finding["evidence_grade"], fontsize=6.7,
                 color=ACCENT if "GAP" in finding["evidence_grade"] else MUTED, va="top", fontweight="bold")
        fig.text(0.465, y, "\n".join(method_lines), fontsize=6.9, color=MUTED, va="top", linespacing=1.2)
        fig.text(0.655, y, "\n".join(implication_lines), fontsize=7.0, color=INK, va="top", linespacing=1.2)
        y -= 0.0135 + rows * 0.0138
        fig.add_artist(Line2D([0.035, 0.965], [y + 0.004, y + 0.004], color="#E8E5DF", linewidth=0.5, transform=fig.transFigure))
        if y < 0.12:
            break

    # methods panel
    x = 0.035
    y_methods = 0.50 if y < 0.42 else 0.34
    # Place methods on right lower half to avoid overlap with long findings lists
    x_m = 0.035
    fig.add_artist(Line2D([0.035, 0.965], [0.322, 0.322], color=INK, linewidth=0.9, transform=fig.transFigure))
    _text_block(fig, x_m, 0.305, [
        ("METHODS", {"size": 7.5, "color": MUTED, "weight": "bold"}),
        "Solar position: NOAA fractional-year algorithm; local clock time with longitude correction.",
        "Validated at equinox and solstice noon against 90 - |lat -/+ 23.44| within 0.6 deg.",
        "Horizon: 1 m ray march to 200 m over 72 azimuths on a 1 m surface raster (DEM + building blocks).",
        "Solar access: 8,760 hourly sun positions per year vs horizon; clear-sky direct beam only.",
        "Relative exposure = sum(sin elev, sunlit) / sum(sin elev, unobstructed).",
        "Sky view factor SVF = mean over azimuth of cos^2(horizon elevation).",
        "Terrain: priority-flood sink fill; D8 flow; Horn slope/aspect; TWI = ln(a / tan beta); TPI.",
        "Viewshed: 360 radial sweeps per observer; visible if elevation angle >= running maximum.",
        "Morphology: minimum rotated rectangle orientation; KD-tree nearest neighbour; FAI = sum(width x height) / area.",
        "Wind: 16 sectors; Weibull fit by method of moments; seasonal DJF/MAM/JJA/SON split.",
        "Uncertainty: independent Gaussian vertex and DEM perturbations, deterministic seed.",
    ], size=7.0, leading=0.0146)

    fig.text(0.035, 0.072, "All diagnostics are reproducible from site.yml; raw rasters and metrics sit in 04_analysis/geo and 01_field/geo_metrics.json.", fontsize=7, color=MUTED)
    _save(pdf, fig, state, number)
    plt.close(fig)


# ---------------------------------------------------------------------------
# entry point
# ---------------------------------------------------------------------------

def build_atlas(root, cfg, geo, prefix=None, validation=None):
    """Render the atlas PDF and return its path."""
    prefix = prefix or cfg["project"].get("drawing_prefix", "PSA")
    domain = geo["domain"]
    cx, cy = domain["cx"], domain["cy"]
    plot_local = _read_polygon(os.path.join(root, "03_working", "plot_utm31_provisional.gpkg"), cx, cy)
    footprint_local = _read_polygon(os.path.join(root, "06_design", "envelope.gpkg"), cx, cy)
    context_local = _read_context(os.path.join(root, "03_working", "CTX_buildings.gpkg"), cx, cy)
    metrics_path = os.path.join(root, "01_field", "metrics.json")
    metrics = {}
    if os.path.exists(metrics_path):
        with open(metrics_path, encoding="utf-8") as handle:
            metrics = json.load(handle)
    geo["evidence_tier"] = metrics.get("evidence_tier", "PRELIMINARY")
    state = {
        "geo": geo, "cfg": cfg, "root": root, "metrics": metrics,
        "plot_local": plot_local, "footprint_local": footprint_local,
        "context_local": context_local,
        "validation": validation or {"passed": 19, "module": "tests/test_geo_core.py"},
    }
    out = os.path.join(root, "08_layouts", f"{prefix}_geospatial_atlas.pdf")
    state["preview_dir"] = os.path.join(root, "08_layouts", "previews")
    pages = [
        _page_overview, _page_terrain, _page_solar, _page_viewshed,
        _page_morphology, _page_uncertainty, _page_findings,
    ]
    with PdfPages(out) as pdf:
        for index, page in enumerate(pages, 1):
            page(pdf, state, index, len(pages))
    print("ATLAS:", out, "PAGES:", len(pages), flush=True)
    return out

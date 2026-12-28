"""Stage 8 wind: convert Open-Meteo JSON to CSV and draw a wind rose SVG."""

import csv
import json
import os
from collections import Counter

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = r"{{WIND_JSON}}"
CSV_OUT = os.path.join(ROOT, "04_analysis", "wind_hourly_2015_2025.csv")
SVG_OUT = os.path.join(ROOT, "04_analysis", "WD_windrose.svg")

BINS = [0, 5, 10, 15, 20, 1000]
BIN_LABELS = ["<5", "5-10", "10-15", "15-20", ">=20"]
SECTORS = 16


def main():
    with open(SOURCE, encoding="utf-8") as handle:
        data = json.load(handle)
    times = data["hourly"]["time"]
    speeds = data["hourly"]["wind_speed_10m"]
    directions = data["hourly"]["wind_direction_10m"]
    grid_lat = data.get("latitude")
    grid_lon = data.get("longitude")

    with open(CSV_OUT, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["time", "wind_speed_10m_kmh", "wind_direction_10m_deg"])
        for t, s, d in zip(times, speeds, directions):
            writer.writerow([t, s, d])

    speeds = np.array([s if s is not None else np.nan for s in speeds], dtype=float)
    directions = np.array([d if d is not None else np.nan for d in directions], dtype=float)
    valid = ~(np.isnan(speeds) | np.isnan(directions))
    speeds, directions = speeds[valid], directions[valid]
    calm = speeds < 1.0

    sector_width = 360.0 / SECTORS
    counts = np.zeros((SECTORS, len(BINS) - 1), dtype=float)
    for speed, direction in zip(speeds[~calm], directions[~calm]):
        sector = int(((direction + sector_width / 2) % 360) // sector_width) % SECTORS
        bin_index = next(i for i in range(len(BINS) - 1) if BINS[i] <= speed < BINS[i + 1])
        counts[sector, bin_index] += 1

    frequency = counts / counts.sum() * 100.0
    axes = plt.subplots(figsize=(8, 8), subplot_kw={"projection": "polar"})[1]
    theta = np.linspace(0, 2 * np.pi, SECTORS, endpoint=False)
    # Speed ramp, grid and type follow the geospatial atlas palette so the
    # sheet chart and the atlas wind rose read as one family.
    colors = ["#DCE6EE", "#A9C6DA", "#6E9DBF", "#3E7198", "#1E4563"]
    bottom = np.zeros(SECTORS)
    for index, color in enumerate(colors):
        axes.bar(
            theta,
            frequency[:, index],
            width=np.deg2rad(sector_width) * 0.92,
            bottom=bottom,
            color=color,
            edgecolor="#FAF8F4",
            linewidth=0.4,
            label=BIN_LABELS[index],
        )
        bottom += frequency[:, index]
    axes.set_theta_zero_location("N")
    axes.set_theta_direction(-1)
    axes.set_thetagrids(np.arange(0, 360, 45), ["N", "NE", "E", "SE", "S", "SW", "W", "NW"])
    axes.tick_params(colors="#5B6472")
    axes.set_yticks([5, 10, 15, 20])
    axes.set_yticklabels(["5%", "10%", "15%", "20%"], fontsize=8, color="#5B6472")
    axes.set_title(
        "{{SITE_NAME}}  |  {{WIND_PERIOD}} hourly wind at 10 m\n"
        f"calm (<1 km/h) excluded: {calm.mean() * 100:.2f}%",
        fontsize=11,
        pad=42,
        color="#15181C",
    )
    legend = axes.legend(title="Speed (km/h)", loc="upper right", bbox_to_anchor=(1.22, 1.08), fontsize=8)
    legend.get_title().set_color("#5B6472")
    for text in legend.get_texts():
        text.set_color("#15181C")
    axes.grid(color="#D5D9DF", linewidth=0.5)
    plt.tight_layout()
    plt.savefig(SVG_OUT, format="svg", bbox_inches="tight", transparent=True)
    plt.close()

    sector_totals = counts.sum(axis=1)
    prevailing = int(np.argmax(sector_totals))
    print("HOURS:", len(times))
    print("VALID:", int(valid.sum()), "CALM %:", round(calm.mean() * 100, 2))
    print("MEAN SPEED km/h:", round(float(speeds[~calm].mean()), 2))
    print("PREVAILING SECTOR:", prevailing * sector_width, "deg")
    summary = {
        "hours": len(times),
        "valid": int(valid.sum()),
        "calm_pct": round(float(calm.mean() * 100), 2),
        "mean_kmh": round(float(speeds[~calm].mean()), 2),
        "mean_all_kmh": round(float(speeds.mean()), 2),
        "mean_note": "mean over non-calm hours (>= 1 km/h)",
        "prevailing_deg": round(prevailing * sector_width, 1),
        "grid_lat": float(grid_lat) if grid_lat is not None else None,
        "grid_lon": float(grid_lon) if grid_lon is not None else None,
    }
    summary_path = os.path.join(os.path.dirname(SVG_OUT), "wind_summary.json")
    with open(summary_path, "w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2)
    print("WROTE:", CSV_OUT, SVG_OUT, summary_path, sep="\n  ")


if __name__ == "__main__":
    main()

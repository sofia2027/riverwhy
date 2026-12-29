"""The picture of the guide: the land above the Yamuna at Delhi, with its rivers and plants.

    python tools/pictures.py <data folder>   ->   docs/media/example.png

It needs net_asia.parquet from maps.py, geopandas, matplotlib and pillow. The fonts load once into the data folder.
"""

import itertools
import sys
from pathlib import Path

import geopandas as gpd
import matplotlib
import numpy as np
import pandas as pd
import pyhydrosheds
import requests
import shapely
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.collections import LineCollection  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402
from matplotlib.patheffects import withStroke  # noqa: E402

import riverwhy as rw  # noqa: E402
from riverwhy import above, places, reasons, tables  # noqa: E402

STATION, REGION, CRS = "GEMSTAT:IND00611", "asia", "EPSG:32643"
BOX = (75.6, 27.0, 79.6, 31.6)
NIGHT, PANEL, EDGE, LAND, WHITE, MUTED, YELLOW = "#061a2b", "#0b2740", "#1d4a70", "#0f3352", "#e8f3fa", "#93b3ca", "#ffd24a"
# River water for each person above, in litres per day: from less than 1,000 to more than 100,000, as in chances.csv.
COLOURS = ["#ff4f6d", "#ff9a4a", "#ffe08a", "#8fd3e8", "#4a9cc9", "#2f6f9e"]
PER_PERSON = 750 / 1e6  # the area of a plant's circle

FONTS = {
    "title": "https://raw.githubusercontent.com/adobe-fonts/source-serif/release/TTF/SourceSerif4Display-SemiboldIt.ttf",
    "text": "https://raw.githubusercontent.com/google/fonts/main/ofl/poppins/Poppins-Regular.ttf",
    "bold": "https://raw.githubusercontent.com/google/fonts/main/ofl/poppins/Poppins-SemiBold.ttf",
}


def font(name: str, folder: Path) -> font_manager.FontProperties:
    path = folder / "fonts" / FONTS[name].rpartition("/")[2]
    if not path.exists():
        path.parent.mkdir(exist_ok=True)
        answer = requests.get(FONTS[name], timeout=60)
        answer.raise_for_status()
        path.write_bytes(answer.content)
    return font_manager.FontProperties(fname=str(path))


class Page:
    """A picture with a coordinate system in pixels, y downwards."""

    def __init__(self, width: int, height: int):
        self.width, self.height, self.texts, self.panel = width, height, [], (width, width)
        self.fig = plt.figure(figsize=(width / 100, height / 100), dpi=100, facecolor=NIGHT)

    def map(self, x: float, y: float, width: float, height: float, bounds) -> plt.Axes:
        ax = self.fig.add_axes([x / self.width, 1 - (y + height) / self.height, width / self.width, height / self.height])
        ax.set(xlim=(bounds[0], bounds[2]), ylim=(bounds[1], bounds[3]))
        ax.set_axis_off()
        return ax

    def cover(self) -> None:
        self.ax = self.fig.add_axes([0, 0, 1, 1], xlim=(0, self.width), ylim=(self.height, 0))
        self.ax.set_axis_off()
        self.ax.patch.set_alpha(0)

    def write(self, x, y, words, size, color=WHITE, font=None, halo=0, **more):
        t = self.ax.text(x, y, words, fontproperties=font or TEXT, fontsize=size * 0.72, color=color, zorder=20, **{"va": "baseline", **more})
        if halo:
            t.set_path_effects([withStroke(linewidth=halo * 0.72, foreground=NIGHT)])
        self.texts.append(t)

    def save(self, path: Path) -> None:
        self.fig.savefig(path, dpi=100, facecolor=NIGHT)
        Image.open(path).convert("RGB").quantize(256, dither=Image.Dither.NONE).save(path, optimize=True)  # a third of the size
        boxes = [(t.get_text(), t.get_window_extent()) for t in self.texts]
        boxes = [(w, shapely.box(e.x0, e.y0 + 0.18 * e.height, e.x1, e.y1 - 0.2 * e.height)) for w, e in boxes]
        for (a, p), (b, q) in itertools.combinations(boxes, 2):
            if p.intersection(q).area > 60:
                print("text on text:", a, "|", b)
        for a, p in boxes:
            if p.bounds[0] < 14 or p.bounds[2] > (self.width - 14 if p.bounds[0] < self.panel[0] else self.panel[1]) or p.bounds[1] < 0 or p.bounds[3] > self.height:
                print("at the edge:", a)
        print(path.name, path.stat().st_size // 1000, "kB")


def rivers(folder: Path) -> gpd.GeoDataFrame:
    """The pieces of river around the place, with the water for each person above, and whether they flow to it."""
    lines = pyhydrosheds.rivers(REGION, bbox=BOX, progress=False).to_crs(CRS)[["HYRIV_ID", "geometry"]]
    net = pd.read_parquet(folder / f"net_{REGION}.parquet", columns=["id", "first", "last", "km_below", "flow"]).set_index("id")
    lines = lines.join(net, on="HYRIV_ID").reset_index(drop=True)
    place = places.find(STATION).spot
    lines["ours"] = place.has_above(lines["first"].to_numpy(), lines.km_below.to_numpy())
    sums = [above.sums(above.Spot(int(r.first), int(r.last), r.km_below, 1.0, r.flow)).litres_per_person if r.ours else np.nan for r in lines.itertuples(index=False)]
    return lines.assign(litres=sums)


def land(lines: gpd.GeoDataFrame, step: float = 1000.0):
    """The land above the place: every square of 1 km whose nearest river flows there."""
    west, south, east, north = lines.total_bounds
    x, y = np.meshgrid(np.arange(west, east, step), np.arange(south, north, step))
    nearest = shapely.STRtree(lines.geometry).nearest(shapely.points(x.ravel(), y.ravel()))
    inside = lines.ours.to_numpy()[nearest].reshape(x.shape)
    squares = shapely.box(x[inside] - step / 2, y[inside] - step / 2, x[inside] + step / 2, y[inside] + step / 2)
    print(f"land on the map {inside.sum() * (step / 1000) ** 2:,.0f} km²")
    return shapely.union_all(squares).buffer(2500).buffer(-5000).buffer(2500)


def yamuna(folder: Path) -> None:
    place = rw.why(STATION)
    lines = rivers(folder)
    area = land(lines)

    def on_map(lat, lon):
        return gpd.GeoSeries.from_xy(np.atleast_1d(lon), np.atleast_1d(lat), crs="EPSG:4326").to_crs(CRS)

    left, bottom, _, top = area.bounds
    x0, y0, high = 90, 236, 1110
    scale = high / (top - bottom)  # pixels per metre
    page = Page(2000, 1500)
    bounds = (left - x0 / scale, bottom - 130 / scale, left + 860 / scale, top + 30 / scale)
    m = page.map(0, y0 - 30, x0 + 860, high + 160, bounds)
    m.add_patch(plt.Polygon(np.array(max(getattr(area, "geoms", [area]), key=lambda g: g.area).exterior.coords), fc=LAND, ec="none", zorder=1))
    widths = 0.6 + 1.0 * np.log10(np.clip(lines.flow, 0.1, 2000) / 0.1)

    others = lines[~lines.ours & (lines.flow >= 5)]  # the rivers next to it fade out
    faint = np.clip(0.75 * (1 - shapely.distance(others.geometry.to_numpy(), area) / 70_000), 0, 1)
    m.add_collection(LineCollection([np.array(g.coords) for g in others.geometry], colors=EDGE, linewidths=widths[others.index] * 0.6, alpha=faint, capstyle="round", zorder=0))
    ours = lines[lines.ours & (lines.flow >= 0.25)].sort_values("flow")
    limits = tables.chances().litres_from.unique()
    m.add_collection(LineCollection([np.array(g.coords) for g in ours.geometry], colors=[COLOURS[i] for i in np.searchsorted(limits, ours.litres, side="right") - 1],
                                    linewidths=widths[ours.index], capstyle="round", zorder=3))
    plants, dots = place.plants, on_map(place.plants.lat, place.plants.lon)
    m.scatter(dots.x, dots.y, s=np.maximum(plants.people_served * PER_PERSON, 16), color=WHITE, alpha=0.42, edgecolor="none", zorder=5)
    m.scatter(dots.x, dots.y, s=np.maximum(plants.people_served * PER_PERSON, 16), color="none", edgecolor=WHITE, linewidth=0.9, zorder=5)
    spot = on_map(place.lat, place.lon).iloc[0]
    m.scatter([spot.x], [spot.y], s=330, color=YELLOW, edgecolor=NIGHT, linewidth=2.5, zorder=8)
    m.set(xlim=(bounds[0], bounds[2]), ylim=(bounds[1], bounds[3]))

    page.cover()
    page.write(x0 - 4, 122, "Why is the Yamuna at Delhi so dirty?", 88, font=TITLE)
    page.write(x0, 182, "You choose a place on a river. riverwhy finds the plants, the people and the water above it, and says if they explain the dirt.", 28.5, MUTED)

    def pixel(lat, lon):
        point = on_map(lat, lon).iloc[0]
        return (point.x - bounds[0]) * scale, y0 - 30 + (bounds[3] - point.y) * scale
    for words, lat, lon, dx, dy, side, size, color in (
            ("Himalaya", 30.98, 78.32, 74, -40, "left", 30, MUTED), ("Shimla", 31.104, 77.173, -24, 8, "right", 26, WHITE), ("Yamuna Nagar", 30.12, 77.29, -48, 8, "right", 26, WHITE),
            ("Panipat", 29.39, 76.97, -48, 8, "right", 26, WHITE), ("Rohtak", 28.90, 76.58, -30, 2, "right", 26, WHITE), ("Delhi", 28.66, 77.22, 56, -26, "left", 34, WHITE),
            ("Yamuna", 29.10, 77.12, 26, 8, "left", 28, MUTED), ("Ganges", 29.75, 78.05, 24, 8, "left", 28, MUTED)):
        x, y = pixel(lat, lon)
        page.write(x + dx, y + dy, words, size, color, BOLD if color == WHITE else None, halo=5, ha=side)
    x, y = pixel(place.lat, place.lon)
    page.write(x + 26, y + 10, "Okhla, the place", 28, YELLOW, BOLD, halo=5)
    page.write(x + 26, y + 44, "we ask about", 28, YELLOW, BOLD, halo=5)

    # How large the circles are
    x, y = 610, 1290
    for people, words in ((1_000_000, "1 million people"), (100_000, "100,000")):
        r = np.sqrt(people * PER_PERSON / np.pi) * 100 / 72
        page.ax.add_patch(plt.Circle((x, y), r, fc=WHITE, ec="none", alpha=0.42))
        page.ax.add_patch(plt.Circle((x, y), r, fc="none", ec=WHITE, lw=0.9))
        page.write(x + 40, y + 9, words, 26, MUTED)
        y += 48
    page.write(588, 1238, "Wastewater plants for", 26, MUTED)

    # What was found
    x, wide = 1010, 900
    page.ax.add_patch(FancyBboxPatch((x, y0), wide, high + 6, boxstyle="round,pad=0,rounding_size=14", fc=PANEL, ec=EDGE, lw=1.6, zorder=8))
    page.panel = x, x + wide - 40
    x += 44
    ammonium = place.water.set_index("substance").loc["ammonium"]
    rows = [(f"{ammonium.middle:.0f} mg/l", "of ammonium, a sign of wastewater.", f"{int(ammonium.dirtier_than)} of 100 measured stations have less."),
            (f"{place.people / 1e6:.0f} million", "people live on the land above it.", f"{place.without_plant / 1e6:.0f} million of them aren't on a listed plant."),
            (f"{len(plants)} plants", f"are listed above it, for {plants.people_served.sum() / 1e6:.1f} million people.", f"{place.share:.0f} of 100 litres here come out of them."),
            (f"{round(place.litres_per_person, -1):.0f} litres", "of river water for each person above,", "on an average day. Dry days have less.")]
    for i, (big, one, two) in enumerate(rows):
        y = y0 + 84 + i * 108
        page.write(x, y, big, 56, YELLOW, TITLE)
        page.write(x + 264, y - 24, one, 26)
        page.write(x + 264, y + 12, two, 26, MUTED)

    y = y0 + 536
    page.ax.plot([x, x + wide - 88], [y - 46] * 2, color=EDGE, lw=1.4, zorder=9)
    page.write(x, y, "The less water for each person, the dirtier the river", 31, font=BOLD)
    page.write(x, y + 42, "Of 100 stations with so much water a day per person,", 26, MUTED)
    page.write(x, y + 78, "this many are among the dirtiest tenth for ammonium:", 26, MUTED)
    of_100 = [reasons.alike("ammonium", limit).of_100 for limit in limits]
    names = [f"less than {limits[1]:,.0f} litres", *(f"{a:,.0f} to {b:,.0f}" for a, b in zip(limits[1:-1], limits[2:])), "more"]
    bars, unit = x + 330, 11.2
    for i, (name, dirty) in enumerate(zip(names, of_100)):
        middle = y + 128 + i * 50
        page.ax.plot([x + 2, x + 34], [middle] * 2, color=COLOURS[i], lw=5, solid_capstyle="round", zorder=10)
        page.write(x + 52, middle + 9, name, 26)
        page.ax.add_patch(plt.Rectangle((bars, middle - 14), dirty * unit, 28, color=COLOURS[i], zorder=10))
        page.write(bars + dirty * unit + 9, middle + 9, f"{dirty:.0f}", 26, font=BOLD)
    end = y + 128 + 5 * 50 + 24
    page.ax.plot([bars + 10 * unit] * 2, [y + 104, end], color=WHITE, lw=1.4, ls=(0, (4, 3)), zorder=12)
    page.write(bars + 10 * unit, end + 26, "10 is normal", 26, MUTED, ha="center")
    page.write(x, end + 26, "Colours as on the map", 26, MUTED)

    page.ax.plot([x, x + wide - 88], [end + 58] * 2, color=EDGE, lw=1.4, zorder=9)
    assert place.reason == "people"
    page.write(x, end + 118, "People and their wastewater are the likely reason.", 40, YELLOW, TITLE)

    page.write(x0, 1430, "Water: the natural flow of 1971 to 2000 plus the water of the plants. Samples of 2020. Fields, farm animals and industry aren't looked at.", 23.5, MUTED)
    page.write(x0, 1464, "Data: HydroWASTE (plants), GHSL (people in 2025), HydroRIVERS (rivers and their water), GRQA (water quality). Drawn with riverwhy.", 23.5, MUTED)
    page.save(ROOT / "docs/media/example.png")
    print(place.people, place.without_plant, len(plants), plants.people_served.sum(), place.share, place.litres_per_person, of_100)


if __name__ == "__main__":
    data = Path(sys.argv[1])
    TITLE, TEXT, BOLD = (font(name, data) for name in FONTS)
    yamuna(data)

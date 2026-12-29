"""For every station and substance the next station up the same river, with the middle values of both.

    python tools/pairs.py <data folder>

If the two have years in common, only the samples of those years count. If no station above has any of the same
years, the nearest one counts whose years are close, with all its samples. Then ``same_years`` is 0.

It runs after pack.py, because it finds the river of each station with the library itself.
"""

import lzma
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path[:0] = [str(Path(__file__).parents[1] / "src"), str(Path(__file__).parent)]
from quality import at_limit  # noqa: E402

from riverwhy import places, reasons, tables  # noqa: E402

SINCE, LEAST = 2000, 6  # samples in the years that both have, at both stations
APART = 0.3  # km. Closer than this it's the same place
GAP = 3  # years at most between the last sample at one station and the first at the other, if they have no year in common
CODES = {"ammonium": ["NH4N", "TAN"], "phosphorus": ["TP"], "BOD": ["BOD5"], "nitrate": ["NO3N"], "oxygen": ["DO"]}


def above_each_station() -> pd.DataFrame:
    """All stations above each station on the same river. Only those that are surely or quite surely on their river."""
    stations = tables.stations()
    good = (stations.sure != "low").to_numpy()
    found = []
    for down in np.flatnonzero(good):
        rows, km = reasons.same_river(places.at_station(int(down)))[0]
        keep = good[rows] & (km >= APART)
        found.append(pd.DataFrame({"down": down, "up": rows[keep], "km": km[keep]}))
    return pd.concat(found, ignore_index=True)


def samples(data: Path, substance: str, codes: list[str]) -> pd.DataFrame:
    """The samples of one substance at the stations that have a useful middle value. If one has two series, the longer one."""
    known = tables.values().query("substance == @substance").station
    row = pd.Series(known.to_numpy(), tables.stations().id[known])
    parts = []
    for code in codes:
        v = pd.read_parquet(data / f"grqa_{code}.parquet", columns=["site", "date", "value", "below"])
        v = v[(v.date.dt.year >= SINCE) & (v.value >= 0)]
        parts.append(pd.DataFrame({"station": v.site.astype(str).map(row), "year": v.date.dt.year, "value": v.value, "below": v.below, "code": code}).dropna(subset="station"))
    v = pd.concat(parts, ignore_index=True)
    size = v.groupby(["station", "code"]).size().reset_index(name="n").sort_values("n", ascending=False).drop_duplicates("station")
    return v.merge(size[["station", "code"]])[["station", "year", "value", "below"]].astype({"station": int})


def compare(links: pd.DataFrame, v: pd.DataFrame, substance: str) -> pd.DataFrame:
    count = v.groupby(["station", "year"]).size().reset_index(name="n")
    both = links.merge(count, left_on="up", right_on="station").merge(count, left_on=["down", "year"], right_on=["station", "year"], suffixes=("_up", "_down"))
    each = both.groupby(["down", "up", "km"]).agg(samples_up=("n_up", "sum"), samples_down=("n_down", "sum"), **{"from": ("year", "min"), "to": ("year", "max")}).reset_index()
    each = each[(each.samples_up >= LEAST) & (each.samples_down >= LEAST)].sort_values(["down", "km"]).drop_duplicates("down")
    years = both.merge(each[["down", "up"]])[["down", "up", "year"]]
    for side in ("up", "down"):
        mine = years.merge(v, left_on=[side, "year"], right_on=["station", "year"])
        each[f"middle_{side}"] = each.down.map(mine.groupby("down").value.median()).round(4)
        below = each.down.map(at_limit(mine, "down")) & (substance != "oxygen")
        each = each[~(below & (each[f"middle_{side}"].map(lambda value: reasons.rank(substance, value)) >= 50))]  # it says nothing, see pack.py
    return each


def other_years(links: pd.DataFrame, substance: str, done: pd.Series) -> pd.DataFrame:
    """The nearest station above for those that have no year in common with any."""
    v = tables.values()
    v = v[v.substance == substance].set_index("station")[["samples", "middle", "from", "to"]]
    both = links[~links.down.isin(done)].join(v.add_suffix("_up"), on="up", how="inner").join(v.add_suffix("_down"), on="down", how="inner")
    both = both[(both.from_up <= both.to_down + GAP) & (both.from_down <= both.to_up + GAP)]
    return both.sort_values(["down", "km"]).drop_duplicates("down").rename(columns={"from_up": "from", "to_up": "to"}).drop(columns=["from_down", "to_down"])


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    links = above_each_station()
    print(f"{len(links):,} links between stations on the same river", flush=True)
    parts = []
    for name, codes in CODES.items():
        same = compare(links, samples(folder, name, codes), name)
        parts += [same.assign(substance=name, same_years=1), other_years(links, name, same.down).assign(substance=name, same_years=0)]
    table = pd.concat(parts, ignore_index=True)
    table = table.assign(km=table.km.round(2)).sort_values(["down", "substance"])[["up", "down", "km", "substance", "same_years", "from", "to", "samples_up", "samples_down", "middle_up", "middle_down"]]
    (tables.DATA / "pairs.csv.xz").write_bytes(lzma.compress(table.to_csv(index=False, lineterminator="\n").encode(), preset=9 | lzma.PRESET_EXTREME))
    print(f"pairs.csv.xz: {len(table):,} rows, {table.groupby(['substance', 'same_years']).size().to_dict()}")

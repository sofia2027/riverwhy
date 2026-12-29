"""Find the stations that ended up on the wrong river, and move them to the small stream next to it.

    python tools/second_look.py <data folder>

Many stations are on a small stream, right before it joins a large river. Without a published size of
their land they often land on the large river. Their names give them away: "Torrente Fersina" is no
name for the Adige. A station is on the wrong river if at least two others on that river share a name,
and none of the others has the station's own name. Then it goes to the nearest other stream within
500 m. If the map has none, it's left out.

Run it after a first ``pack.py``, and then ``pack.py`` again. It writes moved.parquet to the data folder.
"""

import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
import pyhydrosheds
from gaugelink import rivers

sys.path[:0] = [str(Path(__file__).parents[1] / "src"), str(Path(__file__).parent)]
from pack import REGIONS, stems  # noqa: E402

from riverwhy import above, reasons, tables  # noqa: E402

NEAR = 0.5  # km from a station to another stream. Further away it's often a wrong one as well
BONUS = 0.12  # gaugelink prefers larger rivers by this much, in km


def words(stations: pd.DataFrame) -> list[frozenset]:
    return [reasons.name_words(r) for r in stations.river]


class Neighbours:
    """The other stations with a river name on the same river, in the same country."""

    def __init__(self, stations: pd.DataFrame):
        self.words, self.country = words(stations), stations.country.to_numpy()
        self.named = np.array([bool(w) for w in self.words])
        self.first, self.last, self.km, self.stem, self.flow = (stations[c].to_numpy() for c in ("first", "last", "km", "stem", "flow"))
        self.gone = np.zeros(len(stations), bool)  # those already found to be on the wrong river say nothing about it

    def of(self, i: int, first: int, last: int, km: float, stem: int, flow: float) -> np.ndarray:
        here = self.first == first
        up = (((first < self.first) & (self.first < last)) | (here & (self.km >= km))) & (self.stem <= first)
        down = (((self.first < first) & (first < self.last)) | (here & (self.km < km))) & (stem <= self.first)
        alike = np.minimum(self.flow, flow) >= reasons.PART * np.maximum(self.flow, flow)
        rows = np.flatnonzero((up | down) & alike & (abs(self.km - km) <= reasons.NEAR) & self.named & ~self.gone & (self.country == self.country[i]))
        return rows[rows != i]

    def wrong(self, i: int, *place) -> str:
        """The name that the others have, if the station's own name is none of theirs. Otherwise ""."""
        rows = self.of(i, *place)
        if any(self.words[i] & self.words[j] for j in rows):
            return ""
        count = Counter(w for j in rows for w in self.words[j])
        word, n = count.most_common(1)[0] if count else ("", 0)
        return word if n >= 2 else ""


def find_wrong(stations: pd.DataFrame, known: np.ndarray) -> pd.Series:
    """The rows of the stations on the wrong river, and the name of that river."""
    others, found = Neighbours(stations), {}
    asked = [i for i in np.flatnonzero(others.named) if not known[i]]
    for _ in range(3):  # a wrong one says nothing about its river, so after leaving them out look again
        new = {i: name for i in asked if i not in found and (name := others.wrong(i, *stations.loc[i, ["first", "last", "km", "stem", "flow"]]))}
        if not new:
            break
        found |= new
        others.gone[list(new)] = True
        # Someone may only look wrong because of others that are wrong themselves.
        back = [i for i in found if not others.wrong(i, *stations.loc[i, ["first", "last", "km", "stem", "flow"]])]
        for i in back:
            del found[i]
            others.gone[i] = False
    return pd.Series(found, dtype=object)


def other_streams(data: Path, region: str, stations: pd.DataFrame, others: Neighbours) -> pd.DataFrame:
    """The nearest stream within 500 m that isn't the river with the other name."""
    net = pd.read_parquet(data / f"net_{region}.parquet")
    stem = stems(data, region).to_numpy()
    near = rivers.near(pyhydrosheds.rivers(region, progress=False), stations.lat.to_numpy(float), stations.lon.to_numpy(float))
    near = near[near.km <= NEAR]
    near = near.assign(score=near.km - BONUS * np.log(net.upland.to_numpy()[near.piece].clip(1))).sort_values(["row", "score"])
    found = []
    for row, table in near.groupby("row"):
        i = stations.index[row]
        old = stations.loc[i]
        for c in table.itertuples(index=False):
            p = net.loc[c.piece]
            place = int(p["first"]), int(p["last"]), float(p.km_below + (1 - c.along) * p.length), int(stem[c.piece]), float(p.flow)
            lower, upper = sorted([(place[0], place[1], place[3]), (int(old["first"]), int(old["last"]), int(old.stem))], key=lambda x: (x[0], -x[1]))
            same = lower[0] <= upper[0] < lower[1] and upper[2] <= lower[0]
            if not same and not others.wrong(i, *place):
                drains = p.upland - p.catch * (1 - c.along)
                found.append({"id": old.id, "first": place[0], "last": place[1], "km": round(place[2], 2), "along": round(c.along, 3), "flow": round(place[4], 3), "drains": round(drains, 1), "stem": place[3], "km_to_river": round(c.km, 2), "sure": "middle" if drains >= 100 or (drains >= 10 and c.km <= 0.25) else "low"})
                break
    return pd.DataFrame(found)


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    if (folder / "moved.parquet").exists():
        sys.exit("moved.parquet is there already. Delete it, run pack.py, and then this again.")
    stations = tables.stations()
    world = pd.read_parquet(folder / "stations.parquet", columns=["drains_from"])
    known = (world.drains_from.reindex(stations.id) != "river map").to_numpy()  # a published size of the land is better than any name
    wrong = find_wrong(stations, known)
    print(f"{len(wrong):,} of {len(stations):,} stations are on a river that the others call by another name")
    others = Neighbours(stations)
    others.gone[wrong.index] = True
    at = stations.loc[wrong.index]
    parts = [other_streams(folder, region, group, others) for number, group in at.groupby(at["first"] // tables.BLOCK) for region in [REGIONS[number - 1]]]
    moved = pd.concat(parts, ignore_index=True)
    table = at[["id"]].assign(river_there=wrong).merge(moved, on="id", how="left")
    table.to_parquet(folder / "moved.parquet", index=False)
    print(f"{table['first'].notna().sum():,} move to a stream next to it, {table['first'].isna().sum():,} are left out")

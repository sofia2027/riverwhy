"""What explains dirty water? The test behind the words that riverwhy uses.

    python benchmarks/what_explains.py [--write]

It needs nothing but the tables of the library, and takes about half a minute. With --write it also
saves the two small tables that ``reasons.py`` reads: chances.csv and limits.csv.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from riverwhy import above, reasons, tables  # noqa: E402

LITRES = [0, 1_000, 3_000, 10_000, 30_000, 100_000, np.inf]
NAMES = ["below 1,000", "1,000 to 3,000", "3,000 to 10,000", "10,000 to 30,000", "30,000 to 100,000", "above 100,000"]
ADDED = [-np.inf, 1e-9, 1, 5, np.inf]


def everything_above() -> pd.DataFrame:
    """The stations that are surely on the right river, one per place, with all that lies above them."""
    stations = tables.stations()
    spots = [above.Spot(*row) for row in stations[["first", "last", "km", "along", "flow", "drains"]].itertuples(index=False)]
    sums = [above.sums(spot) for spot in spots]
    return stations.assign(plants=[s.plants for s in sums], people=[s.people for s in sums], waste=[s.waste for s in sums], water=[s.waste + s.flow for s in sums],
                           share=[100 * s.share for s in sums], litres=[s.litres_per_person for s in sums])


def stations_alike(places: pd.DataFrame) -> pd.DataFrame:
    """How many stations are among the dirtiest tenth, by the river water for each person above."""
    places = places[places.sure != "low"].drop_duplicates("site")
    values = tables.values().join(places[["litres", "share", "country"]], on="station", how="inner")
    values["dirty"], values["row"] = values["rank"] >= 90, pd.cut(values.litres, LITRES, labels=False, right=False)
    print(f"1. {values.station.nunique():,} stations in {values.country.nunique()} countries\n")
    print("Of 100 stations, how many are among the dirtiest tenth? By litres of river water a day for each person above.")
    table = 100 * values.pivot_table(index="substance", columns="row", values="dirty", aggfunc="mean").loc[list(tables.SUBSTANCES)]
    print(table.round(0).astype(int).set_axis(NAMES, axis=1).to_string(), "\n")
    print("Rank correlation with the measured values: 0 is no connection, 1 a perfect one.")
    ranked = {name: {"water per person": (-d.litres).rank().corr(d["rank"].rank()), "share of plant water": d.share.rank().corr(d["rank"].rank()), "stations": len(d)} for name, d in values.groupby("substance")}
    print(pd.DataFrame(ranked).T.loc[list(tables.SUBSTANCES)].round(2).to_string(), "\n")
    print("The same for ammonium in each country with 60 stations or more. Dirty: of 100 stations, among the dirtiest tenth of the world.")
    rows = []
    for country, d in values[values.substance == "ammonium"].groupby("country"):
        if len(d) >= 60:
            little, much = d[d.litres < 10_000], d[d.litres >= 30_000]
            rows.append((country, len(d), (-d.litres).rank().corr(d["rank"].rank()), len(little), 100 * little.dirty.mean(), len(much), 100 * much.dirty.mean()))
    print(pd.DataFrame(rows, columns=["country", "stations", "correlation", "below 10,000 l", "dirty", "above 30,000 l", "dirty "]).round({"correlation": 2, "dirty": 0, "dirty ": 0}).to_string(index=False), "\n")
    counted = values.groupby(["substance", "row"]).dirty.agg(stations="size", dirty="sum").reset_index()
    return counted.assign(litres_from=counted.row.map(dict(enumerate(LITRES))).astype(int)).drop(columns="row")


def between_stations(places: pd.DataFrame) -> pd.DataFrame:
    """How often does the water get clearly worse between two neighbouring stations?"""
    pairs = tables.pairs()
    up, down = (places.loc[pairs[side]].reset_index(drop=True) for side in ("up", "down"))
    pairs["added"] = 100 * (down.waste - up.waste) / down.water
    pairs["plants"] = down.plants - up.plants
    pairs["times"] = [reasons.times(*row) for row in pairs[["substance", "middle_up", "middle_down"]].itertuples(index=False)]
    steps = pairs[pairs.plants == 0].groupby(["substance", "same_years"]).times.agg(limit=lambda x: x.quantile(0.9), pairs="size").unstack()
    limits = pd.DataFrame({"same_years": steps.limit[1], "other_years": steps.limit[0], "pairs": steps.pairs[1], "pairs_other_years": steps.pairs[0]})
    same = pairs.same_years == 1
    print(f"2. {same.sum():,} comparisons of a station with the next one up the same river in the same years, and {(~same).sum():,} in other years\n")
    pairs = pairs[same]
    pairs = pairs.assign(worse=pairs.times > pairs.substance.map(limits.same_years))
    print("With no plant in between, one comparison in ten rises by more than this many times:")
    print(limits.round(2).loc[list(tables.SUBSTANCES)].to_string(), "\n")
    print("Of 100 comparisons, how many rise by more than that? By the plant water that is added in between, in % of the river.")
    groups = pairs.groupby(["substance", pd.cut(pairs.added, ADDED, labels=["no plant", "up to 1%", "1 to 5%", "above 5%"])], observed=False)
    print((100 * groups.worse.mean()).round(0).unstack().loc[list(tables.SUBSTANCES)].astype(int).to_string())
    print(groups.size().unstack().loc[list(tables.SUBSTANCES)].to_string())
    return limits.reset_index()


if __name__ == "__main__":
    found = everything_above()
    chances, limits = stations_alike(found), between_stations(found)
    if "--write" in sys.argv:
        chances[["substance", "litres_from", "stations", "dirty"]].to_csv(tables.DATA / "chances.csv", index=False, lineterminator="\n")
        limits.round(2).to_csv(tables.DATA / "limits.csv", index=False, lineterminator="\n")

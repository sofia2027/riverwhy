"""What explains dirty water? The test behind the words that riverwhy uses.

    python benchmarks/what_explains.py [--write]

It needs nothing but the tables of the library, and takes less than a minute. With --write it also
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
    numbers = [*stations[["first", "last", "km", "along", "flow", "drains", "lat", "lon"]].itertuples(index=False)]
    spots = [above.Spot(*row) for row in numbers]
    sums = [above.sums(spot) for spot in spots]
    # A plant right next to a station counts as above it, and also as between it and the next one down the river.
    surely = [above.sums(above.Spot(*row[:6])) if len(above.beside(spot)) else s for row, spot, s in zip(numbers, spots, sums)]
    return stations.assign(plants=[s.plants for s in sums], people=[s.people for s in sums], waste=[s.waste for s in sums], water=[s.waste + s.flow for s in sums],
                           share=[100 * s.share for s in sums], litres=[s.litres_per_person for s in sums],
                           surely=[s.plants for s in surely], surely_waste=[s.waste for s in surely])


def stations_alike(places: pd.DataFrame) -> pd.DataFrame:
    """How many stations are among the dirtiest tenth, by the river water for each person above."""
    places = places[places.sure != "low"].drop_duplicates("site")
    values = tables.values().join(places[["litres", "share", "country", "plants", "people"]], on="station", how="inner")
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
    dirty = values[(values.substance == "ammonium") & values.dirty]
    without = dirty[dirty.plants == 0]
    print(f"Of the {len(dirty):,} stations among the dirtiest tenth for ammonium, {len(without):,} have no listed plant above. The middle one of them has {without.people.median():,.0f} people above.")
    print(", ".join(f"{country} {n}" for country, n in without.country.value_counts().head(6).items()), "\n")
    counted = values.groupby(["substance", "row"]).dirty.agg(stations="size", dirty="sum").reset_index()
    return counted.assign(litres_from=counted.row.map(dict(enumerate(LITRES))).astype(int)).drop(columns="row")


def between_stations(places: pd.DataFrame) -> pd.DataFrame:
    """How often does the water get clearly worse between two neighbouring stations?"""
    pairs = reasons.once(tables.pairs()).reset_index(drop=True)
    up, down = (places.loc[pairs[side]].reset_index(drop=True) for side in ("up", "down"))
    pairs["added"] = 100 * (down.waste - up.surely_waste) / down.water
    pairs["plants"] = down.plants - up.surely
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
    print(groups.size().unstack().loc[list(tables.SUBSTANCES)].to_string(), "\n")
    how_sure(pairs)
    return limits.reset_index()


def how_sure(pairs: pd.DataFrame) -> None:
    """How often are the plants really the reason for a step that they could explain, by the grade in ``worse()``?

    Some stretches with a plant would have such a step without it as well. The stretches without a plant show
    how many: each gets the plant water of the others at random, 200 times, and then the same rule decides.
    """
    print("3. Stretches with plants, and how many of them have a clear step that the plants can explain.")
    print("   So many would have one by chance as well, and the rest is due to the plants.")
    chance, rows = np.random.default_rng(1), []
    for substance, (_, strong) in reasons.RAW.items():
        mine = pairs[pairs.substance == substance]
        without = mine[mine.plants == 0]
        grade = np.array([reasons.how_sure(substance, added / 100) for added in mine.added])
        for name in ("high", "middle", "low"):
            some = mine[(mine.plants > 0) & (grade == name)]
            if some.empty:
                continue
            explained = (some.worse & (holds(some.middle_up, some.middle_down, some.added) <= strong)).to_numpy()
            added = chance.choice(some.added.to_numpy(), (200, len(without)))
            by_chance = (without.worse.to_numpy() & (holds(without.middle_up.to_numpy(), without.middle_down.to_numpy(), added) <= strong)).mean()
            again = chance.choice(explained, (2000, len(explained))).mean(axis=1)
            due = 100 * np.clip(1 - by_chance / np.r_[explained.mean(), again].clip(1e-9), 0, 1)
            low5, high95 = np.percentile(due[1:], [5, 95])
            rows.append((substance, name, len(some), explained.sum(), round(by_chance * len(some)), round(due[0]), f"{low5:.0f} and {high95:.0f}"))
    print(pd.DataFrame(rows, columns=["substance", "sure", "stretches", "with a step", "by chance", "of 100 steps due to plants", "likely between"]).to_string(index=False))


def holds(up, down, added):
    """What the plants' water would have to hold, in mg/l."""
    return up + (down - up) / np.maximum(added / 100, 1e-9)


if __name__ == "__main__":
    found = everything_above()
    chances, limits = stations_alike(found), between_stations(found)
    if "--write" in sys.argv:
        chances[["substance", "litres_from", "stations", "dirty"]].to_csv(tables.DATA / "chances.csv", index=False, lineterminator="\n")
        limits.round(2).to_csv(tables.DATA / "limits.csv", index=False, lineterminator="\n")

"""From facts to a reason: what stations with as much water per person look like, and where the water gets worse."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from . import above, places, tables
from .finding import measured

DIRTY = 90  # dirtier than 90 of 100 stations, so among the dirtiest tenth
ASK = 75  # from here on it's worth to look where the water gets worse
LIKELY, UNLIKELY = 20, 5  # of 100 stations alike, how many are in the dirtiest tenth? By definition 10 of all stations are
NEAR, PART = 100, 1 / 3  # stations on the same river: at most 100 km away, and with at least a third of the flow
MOST_STEPS = 25

#: What raw wastewater from towns holds in mg/l, from weak to strong. Henze and Comeau (2008), Wastewater Characterization.
RAW = {"ammonium": (20, 75), "phosphorus": (6, 25), "BOD": (230, 560)}


@dataclass(frozen=True)
class Alike:
    """All stations whose river has about as much water for each person above: how many are in the dirtiest tenth?"""

    substance: str
    stations: int
    dirty: int

    @property
    def of_100(self) -> int:
        return round(100 * self.dirty / self.stations)


def alike(substance: str, litres_per_person: float) -> Alike:
    table = tables.chances()
    table = table[table.substance == substance]
    row = table[table.litres_from <= litres_per_person].iloc[-1]
    return Alike(substance, int(row.stations), int(row.dirty))


def judge(water: pd.DataFrame, litres_per_person: float) -> tuple[str, Alike | None]:
    """Are the people above the reason? ``water`` has the measured values, the worst first."""
    if water.empty:
        return "not measured", alike("ammonium", litres_per_person)
    dirty = water[water.dirtier_than >= DIRTY]
    if dirty.empty:
        return "clean", None
    dirty = dirty[dirty.substance != "nitrate"]
    if dirty.empty:
        return "nitrate", None
    found = alike(dirty.substance.iloc[0], litres_per_person)
    return "people" if found.of_100 >= LIKELY else "not people" if found.of_100 <= UNLIKELY else "partly people", found


def words(reason: str, found: Alike | None, water: pd.DataFrame, people: float) -> list[str]:
    """The judgement in sentences."""
    if reason == "clean":
        if water.dirtier_than.max() >= ASK:
            return ["This water isn't among the dirtiest tenth of all measured stations, but it isn't clean either."]
        return ["This water isn't dirty compared with other measured stations."]
    if reason == "nitrate":
        return ["Only nitrate is among the dirtiest tenth here. People and plants explain little of that:", "in most places it comes from fertilised fields, which riverwhy doesn't look at."]
    like = "where nobody lives above" if people < 0.5 else "with about as much water for each person"
    count = f"Of 100 stations {like}, {found.of_100} are {_tenth(found.substance)}. Normal is 10."
    if reason == "not measured":
        return ["Nobody's measurements of this place are in the archive, so riverwhy can't say if it's dirty.", count]
    first = {
        "people": "People and their wastewater are the likely reason.",
        "partly people": "People and their wastewater can be a part of the reason.",
        "not people": "People don't explain this. The reason is probably something that riverwhy doesn't look at.",
    }[reason]
    return [first, count]


@dataclass(frozen=True)
class Step:
    """Two places on a river between which the water gets clearly worse.

    If ``worse`` is False, it never does on the way up, and this is the highest station with measurements.
    """

    substance: str
    station: str  #: the id of the upper station
    name: str
    km: float  #: how far it is up the river from the place
    below: str  #: the name of the lower station, or of the place itself
    below_id: str | None
    below_km: float
    there: float  #: the middle value at the upper station
    here: float  #: and at the lower one
    times: float
    years: str
    same_years: bool
    worse: bool
    passed: int  #: how many stations are in between, with no clear step to the next one
    overall: float  #: how many times worse the place is than the upper station, all steps together
    plants: pd.DataFrame
    people: float
    needed: float | None  #: what the water of these plants would have to hold in mg/l to make the whole difference


def step(place: places.Place, water: pd.DataFrame) -> Step | None:
    """Goes up the river from station to station, until the water is clearly cleaner.

    Clearly means: a larger step than between nine of ten neighbouring stations without a plant in between.
    It looks at every substance that is high here, the worst first, and takes the first with such a step.
    """
    high = water[water.dirtier_than >= ASK]
    found = [s for s in (_climb(place, *row) for row in high[["substance", "middle"]].itertuples(index=False)) if s is not None]
    return next((s for s in found if s.worse), found[0] if found else None)


def _climb(place: places.Place, substance: str, value: float) -> Step | None:
    down, km, passed, overall, found = place, 0.0, 0, 1.0, None
    while passed < MOST_STEPS:
        link = _own_next(place, substance, value) if down.station is None else _next(down.station, substance)
        if link is None:
            break
        up = places.at_station(link["up"])
        worse = bool(link["times"] >= limit(substance, link["same_years"]))
        found = {**link, "place": up, "below": down, "below_km": km, "worse": worse, "passed": passed + (not worse)}
        km, overall = km + link["km"], overall * link["times"]
        found["total"], found["overall"] = km, overall
        if worse:
            break
        down, passed = up, passed + 1
    if found is None:
        return None
    up, lower = found["place"], found["below"]
    ids, names = tables.stations().id, tables.stations()["name"]
    between = above.between(lower.spot, up.spot)
    more = max(above.people(lower.spot) - above.people(up.spot), 0)
    return Step(substance, ids[up.station], places.readable(names[up.station]), round(found["total"], 3),
                lower.name if lower.station is None else places.readable(names[lower.station]), None if lower.station is None else ids[lower.station], round(found["below_km"], 3),
                found["there"], found["here"], found["times"], found["years"], found["same_years"], found["worse"], found["passed"], found["overall"], between, more,
                needed(substance, found["there"], found["here"], added(between, lower.spot)))


def _next(station: int, substance: str) -> dict | None:
    """The next station up the same river, with the middle values of the years that both have."""
    table = tables.pairs()
    table = table[(table.down == station) & (table.substance == substance)]
    if table.empty:
        return None
    r = table.sort_values("km").iloc[0]
    return {"up": int(r.up), "km": float(r.km), "there": float(r.middle_up), "here": float(r.middle_down), "times": times(substance, r.middle_up, r.middle_down), "years": years(r["from"], r["to"]), "same_years": bool(r.same_years)}


def _own_next(place: places.Place, substance: str, value: float) -> dict | None:
    """The same for a place that isn't a station: the nearest measured station above."""
    table = neighbours(place)
    table = table[(table.side == "above") & table[substance].notna()]
    if table.empty:
        return None
    r = table.iloc[0]
    row = int(tables.stations().index[tables.stations().id == r.station][0])
    v = tables.values()
    v = v[(v.station == row) & (v.substance == substance)].iloc[0]
    return {"up": row, "km": float(r.km), "there": float(v.middle), "here": float(value), "times": times(substance, v.middle, value), "years": years(v["from"], v["to"]), "same_years": False}


def once(pairs: pd.DataFrame) -> pd.DataFrame:
    """The comparisons with each pair of places only once: the one with the most samples.

    Many places are in the archive twice, because two agencies sent the samples of the same station.
    """
    site = tables.stations().site
    ordered = pairs.assign(there=pairs.up.map(site), here=pairs.down.map(site)).sort_values(["same_years", "samples_down"], ascending=False, kind="stable")
    return pairs.loc[ordered.drop_duplicates(["substance", "there", "here"]).index].sort_index()


def neighbours(place: places.Place) -> pd.DataFrame:
    """The measured stations on the same river, the nearest first."""
    (up, up_km), (down, down_km) = same_river(place)
    found = measured(pd.Index(np.concatenate([up, down]).astype(int))).drop(columns="country")
    found.insert(2, "side", ["above"] * len(up) + ["below"] * len(down))
    found.insert(3, "km", np.concatenate([up_km, down_km]).round(1))
    return found


def same_river(place: places.Place) -> tuple[tuple[np.ndarray, np.ndarray], tuple[np.ndarray, np.ndarray]]:
    """The rows of the stations on the same river, above and below a place, with the way to them in km.

    At every confluence the river goes on in the larger branch. ``stem`` is the number of the lowest
    piece of a river, so a station is on the main river of a place below it if its stem goes that far.
    """
    table, here = tables.stations(), place.spot
    first, last, km, stem = (table[c].to_numpy() for c in ("first", "last", "km", "stem"))
    up, down = np.full(len(table), np.inf), np.full(len(table), np.inf)
    for point, way in above.points(here):
        at = point.has_above(first, km) & (stem <= point.first)
        up[at] = np.minimum(up[at], way + km[at] - point.km)
    own_stem = None if place.station is None else stem[place.station]
    for way, piece, piece_km in _ways_down(here, own_stem):
        at = ((first < piece) & (piece < last)) | ((first == piece) & (km < piece_km))
        if own_stem is not None and piece == here.first:
            at &= first >= own_stem
        down[at] = np.minimum(down[at], way + piece_km - km[at])
    flow, found = above.flow(here), []
    for way in (up, down):
        rows = [int(r) for r in np.flatnonzero(way <= NEAR) if r != place.station and _can_be_the_same(place.station, r)]
        there = [above.flow(places.at_station(r).spot) for r in rows]
        rows = np.array([r for r, f in zip(rows, there) if min(f, flow) >= PART * max(f, flow)], dtype=int)
        rows = rows[np.argsort(way[rows], kind="stable")]
        found.append((rows, way[rows]))
    return found[0], found[1]


def _can_be_the_same(station: int | None, other: int) -> bool:
    """False if two stations in one country are named after different rivers.

    Then one of them is on a small stream that the map doesn't have, and ended up on the river next to it.
    """
    if station is None:
        return True
    table = tables.stations()
    one, two = name_words(table.river[station]), name_words(table.river[other])
    return not one or not two or table.country[station] != table.country[other] or bool(one & two)


def name_words(river: str) -> frozenset[str]:
    """The words that make a river's name its own: without those for stream, small or north, in many languages."""
    return frozenset(river.split()) - _COMMON


_COMMON = frozenset("""
    branch brook run fork stream channel ditch drain bayou swamp slough pond spring springs lake gulch valley hill road mill mile bridge weir dam outlet outflow inlet mouth
    little big great grand north south east west middle upper lower old new red white black before after down above below with from water town
    doplyw dopl kanal struga potok strumien rzeka zbiornik mlynowka jez row spod woda stara stary mala maly nowa nowy czarna biala
    torrente arroyo fiume fosso fossa rio quebrada scolo roggia vallone canale canal ponte puente ponticello dietro monte valle strada via foce confluenza lago
    ruisseau rau ruisseaux fleuve petit petite grande san santa santo saint los las bach graben alte neue spruit vlei kill row sampler cmnt
""".split())


def _ways_down(here: above.Spot, stem: int | None):
    """The place itself, and the start of every branch that takes water from below it: km from the place, and where."""
    yield 0.0, here.first, here.km
    s = tables.splits()
    first = s["first"].to_numpy()
    lies_above = ((first < here.first) & (here.first < s["last"].to_numpy())) | ((first == here.first) & (here.km > s.km.to_numpy()))
    if stem is not None:
        lies_above &= stem <= first
    for row in np.flatnonzero(lies_above):
        yield here.km - float(s.km.iloc[row]), int(s.starts.iloc[row]), float(s.starts_km.iloc[row])


def added(between: pd.DataFrame, lower: above.Spot) -> float:
    """The part of the river at the lower place that comes out of the plants in between, on an average day: 0 to 1."""
    water = above.sums(lower)
    return between.m3.sum() / 86400 / (water.flow + water.waste) if len(between) else 0.0


def needed(substance: str, there: float, here: float, part: float) -> float | None:
    """What the plants' water would have to hold to make the river as dirty as it is, in mg/l.

    Simple mixing: the river comes with what it has at the upper place, and the plants add the rest.
    For nitrate and oxygen this says nothing: they change on the way, without any plant.
    """
    return there + (here - there) / part if substance in RAW and part > 0 else None


def how_sure(substance: str, part: float) -> str:
    """How sure it is that the plants in between are the reason, by the part of the river that is their water.

    benchmarks/what_explains.py counted how often such a step comes with plants, and how often without.
    BOD, nitrate and oxygen change for many other reasons, so they are one grade less sure.
    """
    grade = int(part >= 0.01) + int(part >= 0.05) - int(substance not in ("ammonium", "phosphorus"))
    return ("low", "middle", "high")[max(grade, 0)]


def limit(substance: str, same_years: bool) -> float:
    """From how many times on the water is clearly worse."""
    return float(tables.limits().loc[substance, "same_years" if same_years else "other_years"])


def rank(substance: str, value: float) -> float:
    """Of 100 stations, how many are cleaner than this?"""
    scale = tables.ranks()[substance].to_numpy()  # from the cleanest station to the dirtiest
    if substance == "oxygen":
        scale, value = -scale, -value
    return float(100 * (np.searchsorted(scale, value, "left") + np.searchsorted(scale, value, "right")) / 2 / len(scale))


def times(substance: str, there: float, here: float) -> float:
    """How many times worse the lower place is. For oxygen, less is worse."""
    low, high = max(float(there), 0.001), max(float(here), 0.001)
    return low / high if substance == "oxygen" else high / low


def _tenth(substance: str) -> str:
    return "in the tenth with the least oxygen" if substance == "oxygen" else f"among the dirtiest tenth for {substance}"


def years(first, last) -> str:
    return f"{int(first)}" if first == last else f"{int(first)} to {int(last)}"

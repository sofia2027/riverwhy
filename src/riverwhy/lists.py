"""The same questions for many places at once."""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import above, places, reasons, tables
from .finding import PlaceError, _choose

ADDS = ["sure", "km_to_river", "land_km2", "flow_m3s", "people", "plants", "people_served", "share", "litres_per_person", "why_sure"]


def worse(country: str | None = None, substance: str = "ammonium", *, near=None, within: float = 50, by_plants: bool = True) -> pd.DataFrame:
    """Which wastewater plants have clearly dirtier water below them than above? The surest first.

    country      a country in English
    substance    ammonium, phosphorus, BOD, nitrate or oxygen
    near         a place as (lat, lon), and ``within`` how many km around it
    by_plants    False for the other places: the water gets clearly worse, and no listed plant explains it

    Each row is a stretch of river between two measured stations:

    above, below          their middle values in mg/l, and ``times`` how many times worse the lower one is
    same_years            True if both are from the same ``years``. If not, only larger steps count
    plants                how many plants are in between, side rivers included, with the ``largest_plant``, how
                          far it is up the river, the people it serves and the water that comes out of it
    share_added           of 100 litres in the river below, how many come out of these plants on an average day
    needed                what the plants' water would have to hold to cause this, in mg/l. Raw wastewater
                          holds up to 75 of ammonium, 25 of phosphorus and 560 of BOD, so more can't be
    sure                  how sure it is that the plants are the reason, by the water that they add: high from 5
                          of 100 litres on, middle from 1 on, low below. BOD, nitrate and oxygen are one
                          grade lower. The guide says how often each is right
    people                how many people live in between

    It's a list of places to look at first, and no proof against any plant.
    """
    if substance not in tables.SUBSTANCES:
        raise ValueError(f"There's nothing for {substance!r}. The archive has {', '.join(tables.SUBSTANCES)}.")
    stations, pairs = tables.stations(), tables.pairs()
    chosen, _ = _choose(stations, "stations", None, country, near, within)
    pairs = reasons.once(pairs[(pairs.substance == substance) & pairs.down.isin(chosen)])
    pairs = pairs.assign(times=[reasons.times(substance, a, b) for a, b in zip(pairs.middle_up, pairs.middle_down)], dirtier_than=[reasons.rank(substance, v) for v in pairs.middle_down])
    least = pairs.same_years.map({1: reasons.limit(substance, True), 0: reasons.limit(substance, False)})
    pairs = pairs[(pairs.times >= least) & (pairs.dirtier_than >= 50)]
    rows = []
    for p in pairs.to_dict("records"):
        up, down = places.at_station(p["up"]).spot, places.at_station(p["down"]).spot
        between = above.between(down, up)
        part = reasons.added(between, down)
        needed = reasons.needed(substance, p["middle_up"], p["middle_down"], part)
        if by_plants != (len(between) > 0 and (needed is None or needed <= reasons.RAW[substance][1])):
            continue
        largest = between.loc[between.m3.idxmax()] if len(between) else None
        s, t = stations.loc[p["up"]], stations.loc[p["down"]]
        rows.append({
            "country": t.country, "substance": substance, "station_above": s.id, "name_above": s["name"], "station_below": t.id, "name_below": t["name"], "lat": t.lat, "lon": t.lon,
            "km": p["km"], "above": p["middle_up"], "below": p["middle_down"], "times": round(p["times"], 1), "dirtier_than": round(p["dirtier_than"], 1), "years": reasons.years(p["from"], p["to"]), "same_years": bool(p["same_years"]),
            "plants": len(between), "largest_plant": "" if largest is None else largest["name"] or "Name not available", "km_to_plant": np.nan if largest is None else round(largest.km_up, 1), "people_served": 0 if largest is None else int(largest.served), "m3_per_day": 0 if largest is None else round(largest.m3),
            "treatment": None if largest is None else tables.LEVELS.get(largest.level), "share_added": round(100 * part, 1), "needed": np.nan if needed is None else round(needed, 1),
            "sure": reasons.how_sure(substance, part) if by_plants else "none", "people": round(max(above.people(down) - above.people(up), 0)),
        })
    columns = ["country", "substance", "station_above", "name_above", "station_below", "name_below", "lat", "lon", "km", "above", "below", "times", "dirtier_than", "years", "same_years", "plants", "largest_plant", "km_to_plant", "people_served", "m3_per_day", "treatment", "share_added", "needed", "sure", "people"]
    table = pd.DataFrame(rows, columns=columns).sort_values("times", ascending=False, kind="stable")
    return table.sort_values("sure", key=lambda s: s.map({"high": 0, "middle": 1, "low": 2}), kind="stable", ignore_index=True) if by_plants else table.reset_index(drop=True)


def add(table: pd.DataFrame) -> pd.DataFrame:
    """Your table of places, with what lies above each of them.

    The table needs the columns ``lat`` and ``lon``, or ``station`` with ids of stations. If it has the
    columns ``river`` and ``area_km2``, they help to find the right river. New columns:

    sure, km_to_river           how sure it is that this is the river of the place, and how far away it is
    land_km2, flow_m3s          the land above it, and the average flow without the plants' water. Where a river
                                divides, the map doesn't say how much water each branch gets, so there it's empty
    people                      the people who live above
    plants, people_served       the wastewater plants above, and the people they serve
    share                       of 100 litres in the river, how many come out of plants on an average day
    litres_per_person           the river's water on an average day for each person above
    why_sure                    how the river was found, or why there is none. For stations it's empty
    """
    if not isinstance(table, pd.DataFrame):
        raise TypeError(f"riverwhy.add takes a pandas table with the columns lat and lon, or station, not {type(table).__name__}.")
    taken = [c for c in ADDS if c in table.columns]
    if taken:
        raise ValueError(f"Your table already has {', '.join(taken)}. Please rename or drop that first, so that nothing of yours gets lost.")
    names = {str(c).strip().casefold(): c for c in table.columns}
    lat, lon = (next((names[n] for n in options if n in names), None) for options in (("lat", "latitude"), ("lon", "lng", "long", "longitude")))
    if "station" in names:
        found = [places.find(str(s)) for s in table[names["station"]]]
    elif lat is not None and lon is not None:
        river, area = (table[names[n]].tolist() if n in names else None for n in ("river", "area_km2"))
        found = places.on_rivers(table[lat].tolist(), table[lon].tolist(), area, river)
    else:
        raise ValueError("riverwhy.add looks for the columns lat and lon, or station, and your table doesn't have them.")
    rows = [_row(place) for place in found]
    return table.assign(**{name: pd.Series([row[name] for row in rows], table.index) for name in ADDS})


def _row(place: places.Place | PlaceError) -> dict:
    if isinstance(place, PlaceError):
        return {name: np.nan for name in ADDS} | {"sure": "none", "why_sure": str(place)}
    s = above.sums(place.spot)
    return {
        "sure": place.sure, "km_to_river": round(place.km_to_river, 2), "land_km2": round(place.spot.drains, 1), "flow_m3s": np.nan if above.branch(place.spot) else round(s.flow, 3), "people": round(s.people),
        "plants": s.plants, "people_served": round(s.served), "share": round(100 * s.share, 1), "litres_per_person": round(s.litres_per_person) if s.people or s.served else float("inf"), "why_sure": place.why,
    }

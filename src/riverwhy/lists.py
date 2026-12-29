"""The same questions for many places at once."""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import above, places, reasons, tables
from .finding import PlaceError, _choose

ADDS = ["sure", "km_to_river", "land_km2", "flow_m3s", "people", "plants", "people_served", "share", "litres_per_person", "why_sure"]


def worse(country: str | None = None, substance: str = "ammonium", *, near=None, within: float = 50) -> pd.DataFrame:
    """Where does the water get clearly worse, with a wastewater plant in between? The largest steps first.

    country      a country in English
    substance    ammonium, phosphorus, BOD, nitrate or oxygen
    near         a place as (lat, lon), and ``within`` how many km around it

    Each row is a piece of river between two measured stations. ``above`` and ``below`` are their middle
    values. They are from the same years, or ``same_years`` is False: then the years are those of the upper
    station, and only larger steps count. A plant in between is a place to start looking, and no proof.
    """
    if substance not in tables.SUBSTANCES:
        raise ValueError(f"There's nothing for {substance!r}. The archive has {', '.join(tables.SUBSTANCES)}.")
    stations, pairs = tables.stations(), tables.pairs()
    chosen, _ = _choose(stations, "stations", None, country, near, within)
    pairs = pairs[(pairs.substance == substance) & pairs.down.isin(chosen)]
    pairs = pairs.assign(times=[reasons.times(substance, a, b) for a, b in zip(pairs.middle_up, pairs.middle_down)], dirtier_than=[reasons.rank(substance, v) for v in pairs.middle_down])
    least = pairs.same_years.map({1: reasons.limit(substance, True), 0: reasons.limit(substance, False)})
    pairs = pairs[(pairs.times >= least) & (pairs.dirtier_than >= 50)]
    rows = []
    for p in pairs.to_dict("records"):
        up, down = places.at_station(p["up"]).spot, places.at_station(p["down"]).spot
        between = above.between(down, up)
        if between.empty:
            continue
        largest = between.loc[between.m3.idxmax()]
        water = above.sums(down)
        s, t = stations.loc[p["up"]], stations.loc[p["down"]]
        rows.append({
            "country": t.country, "substance": substance, "station_above": s.id, "name_above": s["name"], "station_below": t.id, "name_below": t["name"], "lat": t.lat, "lon": t.lon,
            "km": p["km"], "above": p["middle_up"], "below": p["middle_down"], "times": round(p["times"], 1), "dirtier_than": round(p["dirtier_than"], 1), "years": reasons.years(p["from"], p["to"]), "same_years": bool(p["same_years"]),
            "plants": len(between), "largest_plant": largest["name"] or "Name not available", "people_served": int(largest.served), "treatment": tables.LEVELS.get(largest.level),
            "share_added": round(100 * between.m3.sum() / 86400 / (water.flow + water.waste), 1),
        })
    columns = ["country", "substance", "station_above", "name_above", "station_below", "name_below", "lat", "lon", "km", "above", "below", "times", "dirtier_than", "years", "same_years", "plants", "largest_plant", "people_served", "treatment", "share_added"]
    return pd.DataFrame(rows, columns=columns).sort_values("times", ascending=False, kind="stable", ignore_index=True)


def add(table: pd.DataFrame) -> pd.DataFrame:
    """Your table of places, with what lies above each of them.

    The table needs the columns ``lat`` and ``lon``, or ``station`` with ids of stations. If it has the
    columns ``river`` and ``area_km2``, they help to find the right river. New columns:

    sure, km_to_river           how sure it is that this is the river of the place, and how far away it is
    land_km2, flow_m3s          the land above it, and the average flow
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
        found = places.on_rivers(table[lat].tolist(), table[lon].tolist(), river, area)
    else:
        raise ValueError("riverwhy.add looks for the columns lat and lon, or station, and your table doesn't have them.")
    rows = [_row(place) for place in found]
    return table.assign(**{name: pd.Series([row[name] for row in rows], table.index) for name in ADDS})


def _row(place: places.Place | PlaceError) -> dict:
    if isinstance(place, PlaceError):
        return {name: np.nan for name in ADDS} | {"sure": "none", "why_sure": str(place)}
    s = above.sums(place.spot)
    return {
        "sure": place.sure, "km_to_river": round(place.km_to_river, 2), "land_km2": round(place.spot.drains, 1), "flow_m3s": round(s.flow, 3), "people": round(s.people),
        "plants": s.plants, "people_served": round(s.served), "share": round(100 * s.share, 1), "litres_per_person": round(s.litres_per_person) if s.people else float("inf"), "why_sure": place.why,
    }

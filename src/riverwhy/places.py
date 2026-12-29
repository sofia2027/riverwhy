"""From what someone types to a place on a river: a measured station, or any point."""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from numbers import Real

import numpy as np
import pandas as pd

from . import tables
from .above import Spot
from .finding import PlaceError, check_place, key, stations
from .writing import distance, many, short, spot

_SMALL = {"ul", "al", "nr", "am", "an", "at", "on", "of", "the", "de", "du", "des", "la", "le", "les", "sur", "di", "del", "della", "da", "do", "dos", "in", "pod", "nad", "przy", "a", "and", "near", "below", "above", "aval", "amont"}


#: gaugelink is also asked for a river of each of these sizes around a place, in km² of land. So all of them are known.
_SIZES = 4 * 2.0 ** np.arange(21)
#: Someone may have meant a larger river that is this close.
_MIXED_UP_KM = 2.0


@dataclass(frozen=True)
class Nearby:
    """A river close to a place, with its nearest point."""

    km: float
    lat: float
    lon: float
    first: int
    flow: float

    def compared_with(self, flow: float) -> str:
        times = self.flow / flow if flow else 0
        return f"A river with {short(times) if times < 10 else many(times, 2)} times as much water" if times else "A larger river"


@dataclass(frozen=True)
class Place:
    """A place on a river. ``station`` is its row in the table of stations, if it is one."""

    name: str
    lat: float
    lon: float
    spot: Spot
    sure: str  #: how sure it is that this is the right river: high, middle or low
    km_to_river: float
    station: int | None = None
    why: str = ""  #: what gaugelink says about its choice
    larger: Nearby | None = None  #: a much larger river next to it


def find(place, *, area_km2: float | None = None) -> Place:
    """The place that someone means: the id or the name of a station, or (lat, lon)."""
    if not isinstance(place, str):
        return on_river(*check_place(place), _check_area(area_km2))
    if area_km2 is not None:
        raise ValueError("area_km2 helps to find the river of a point. A station is on its river already.")
    return at_station(_which(place))


def at_station(row: int) -> Place:
    s = tables.stations().loc[row]
    spot = Spot(int(s["first"]), int(s["last"]), s.km, s.along, s.flow, s.drains, s.lat, s.lon)
    country = f", {s.country}" if isinstance(s.country, str) else ""
    return Place(readable(s["name"]) + country, s.lat, s.lon, spot, s.sure, s.km_to_river, row)


@lru_cache(maxsize=512)
def on_river(lat: float, lon: float, area_km2: float | None) -> Place:
    """Any point, on the river that gaugelink finds for it. This reads the river map of the region."""
    found = on_rivers([lat], [lon], [area_km2], look_around=True)[0]
    if isinstance(found, PlaceError):
        raise found
    return found


def on_rivers(lats: list, lons: list, areas: list | None = None, rivers: list | None = None, look_around: bool = False) -> list[Place | PlaceError]:
    """The same for many points in one go, so that each map is read only once. A point without a river gives the error.

    ``rivers`` are names. They only help if several points are on the same river, because gaugelink compares them.
    """
    n, gaugelink = len(lats), _gaugelink()
    asked = pd.DataFrame({"station_id": [f"place {i}" for i in range(n)], "latitude": lats, "longitude": lons,
                          "river": rivers or [None] * n, "drainage_area_km2": pd.to_numeric(pd.Series(areas or [None] * n, dtype=object), errors="coerce").astype(float)})
    found = [PlaceError(f"The place {lat:g}, {lon:g} is not on any of the river maps. {_SWAPPED}") for lat, lon in zip(lats, lons)]
    for region, rows in gaugelink.regions.split(np.array(lats, float), np.array(lons, float)).items():
        known = tables.checks()
        known = known[known.region == region].reset_index(drop=True)
        here, m = asked.iloc[rows], len(rows)
        check = pd.DataFrame({"station_id": [f"check {i}" for i in known.index], "latitude": known.lat, "longitude": known.lon})
        around = [here.assign(station_id=[f"size {size:.0f} {i}" for i in rows], drainage_area_km2=size) for size in _SIZES] if look_around else []
        table = gaugelink.place(pd.concat([here, check, *around], ignore_index=True), region)
        checked = table.iloc[m:m + len(known)]
        if checked.branch_first.tolist() != known["first"].tolist() or checked.branch_last.tolist() != known["last"].tolist():
            raise RuntimeError("The river map or gaugelink has changed since the tables of riverwhy were made, so its answers would be wrong. Please install the newest riverwhy.")
        for k, (i, row) in enumerate(zip(rows, table.itertuples(index=False))):
            others, area = _nearby(table.iloc[m + len(known) + k::m]) if look_around else [], asked.drainage_area_km2[i]
            if row.sure != "none":
                found[i] = _on_piece(lats[i], lons[i], row, others if np.isnan(area) else [])  # who gives the land means that river
            else:
                found[i] = PlaceError(_no_river(lats[i], lons[i], area, others) if look_around else row.why)
    return found


def _on_piece(lat: float, lon: float, row, others: list[Nearby]) -> Place:
    first, last = int(row.branch_first), int(row.branch_last)
    # Where the point lies on its piece isn't known here, so half of the people on that piece count.
    spot = Spot(first, last, float(row.km_to_mouth), 0.5, _flow(first, last), float(row.drains_km2), lat, lon)
    larger = _larger(first, spot.flow, [r for r in others if r.km <= _MIXED_UP_KM]) if first != last else None  # a missing bit has nothing to compare
    return Place(f"{lat:g}, {lon:g}", lat, lon, spot, row.sure, float(row.km_to_river), why=row.why, larger=larger)


def _flow(first: int, last: int) -> float:
    block = first // tables.BLOCK * tables.BLOCK
    return 0.0 if first == last else float(tables.flows(block)[first - block])  # a bit that the map is missing has no flow of its own


def _nearby(table: pd.DataFrame) -> list[Nearby]:
    """The rivers around a place, the nearest first."""
    rows = table[table.sure != "none"].drop_duplicates("branch_first").sort_values("km_to_river", kind="stable")
    return [Nearby(float(r.km_to_river), float(r.river_lat), float(r.river_lon), int(r.branch_first), _flow(int(r.branch_first), int(r.branch_last))) for r in rows.itertuples(index=False)]


_SWAPPED = "Please check that the first number is the latitude."


def _no_river(lat: float, lon: float, area: float, others: list[Nearby]) -> str:
    """Why there is none, and where the nearest ones are."""
    here = f"{lat:g}, {lon:g}"
    if not others:
        return f"There's no river within 5 km of {here} on the map. {_SWAPPED}"
    nearest = others[0]
    text = f"There's no river within 1 km of {here} on the map." if np.isnan(area) else f"No river within 5 km of {here} has about {many(area)} km² of land on the map."
    text += f" The nearest one is {distance(nearest.km)} away, at {spot(nearest.lat, nearest.lon)}."
    larger = _larger(nearest.first, nearest.flow, others)
    if larger is not None:
        text += f" {larger.compared_with(nearest.flow).replace('A river', 'One').replace('A larger river', 'A larger one')} is {distance(larger.km)} away, at {spot(larger.lat, larger.lon)}."
    return text


def _larger(first: int, flow: float, others: list[Nearby]) -> Nearby | None:
    """The largest river of the others, if it has more than twice the water."""
    found = [r for r in others if r.first != first and r.flow > 2 * flow]
    return max(found, key=lambda r: r.flow, default=None)


def readable(name: str) -> str:
    """A station's name for reading: many sources write it in capitals."""
    if not name:
        return "Name not available"
    if name != name.upper() or not any(c.isalpha() for c in name):
        return name
    words = [w.lower() if w.lower() in _SMALL and i else w if any(c.isdigit() for c in w) or _short_form(w) else re.sub(r"[^\W\d_]+", lambda part: part[0].capitalize(), w) for i, w in enumerate(name.split(" "))]
    return re.sub(r"(?<=[^\W\d_]['’])S\b", "s", " ".join(words))


def _short_form(word: str) -> bool:
    """DWJ and WWTP are no words: they have no vowel. ST is one, for Saint."""
    return word.isalpha() and len(word) > 2 and not set("AEIOUYÀÁÂÃÄÅÆÈÉÊËÌÍÎÏÒÓÔÕÖØŒÙÚÛÜÝ") & set(word)


def _which(text: str) -> int:
    """The row of a station, by its id or by a name that only one station has."""
    table = tables.stations()
    ids = table.id.str.casefold()
    asked = text.strip().casefold()
    rows = table.index[(ids == asked) | (ids.str.partition(":")[2] == asked)]
    if len(rows) == 1:
        return int(rows[0])
    if not key(text):
        raise PlaceError("Please give the id or the name of a station, or a place as (lat, lon).")
    found = stations(text)
    if len(found) == 0:
        raise PlaceError(f"No station is called {text!r}. riverwhy.stations(country=…) and riverwhy.stations(near=(lat, lon)) show what there is. For any other place, give (lat, lon).")
    if len(found) == 1:
        return int(table.index[table.id == found.station[0]][0])
    some = "\n".join(f"    {s.station:<28} {readable(s.name)}, {s.country}" for s in found.head(8).itertuples(index=False))
    raise PlaceError(f"{len(found)} stations have {text!r} in their name. Please take one of their ids, for example:\n{some}\nriverwhy.stations({text!r}) shows all of them.")


def _check_area(area) -> float | None:
    if area is None:
        return None
    if not isinstance(area, (Real, np.number)) or isinstance(area, bool) or not 0 < area < float("inf"):
        raise ValueError(f"area_km2 is the land that drains to the place, a number above 0, not {area!r}.")
    return float(area)


def _gaugelink():
    import gaugelink

    return gaugelink


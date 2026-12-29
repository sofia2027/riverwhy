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

_SMALL = {"ul", "al", "nr", "am", "an", "at", "on", "of", "the", "de", "du", "des", "la", "le", "les", "sur", "di", "del", "della", "da", "do", "dos", "in", "pod", "nad", "przy", "a", "and", "near", "below", "above", "aval", "amont"}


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


def find(place, *, river: str | None = None, area_km2: float | None = None) -> Place:
    """The place that someone means: the id or the name of a station, or (lat, lon)."""
    if not isinstance(place, str):
        return on_river(*check_place(place), river, _check_area(area_km2))
    if river is not None or area_km2 is not None:
        raise ValueError("river and area_km2 help to find the river of a point. A station is on its river already.")
    return at_station(_which(place))


def at_station(row: int) -> Place:
    s = tables.stations().loc[row]
    spot = Spot(int(s["first"]), int(s["last"]), s.km, s.along, s.flow, s.drains)
    country = f", {s.country}" if isinstance(s.country, str) else ""
    return Place(readable(s["name"]) + country, s.lat, s.lon, spot, s.sure, s.km_to_river, row)


@lru_cache(maxsize=512)
def on_river(lat: float, lon: float, river: str | None, area_km2: float | None) -> Place:
    """Any point, on the river that gaugelink finds for it. This reads the river map of the region."""
    found = on_rivers([lat], [lon], [river], [area_km2])[0]
    if isinstance(found, PlaceError):
        raise found
    return found


def on_rivers(lats: list, lons: list, rivers: list | None = None, areas: list | None = None) -> list[Place | PlaceError]:
    """The same for many points in one go, so that each map is read only once. A point without a river gives the error."""
    n, gaugelink = len(lats), _gaugelink()
    asked = pd.DataFrame({"station_id": [f"place {i}" for i in range(n)], "latitude": lats, "longitude": lons,
                          "river": rivers or [None] * n, "drainage_area_km2": pd.to_numeric(pd.Series(areas or [None] * n, dtype=object), errors="coerce").astype(float)})
    found = [_nothing_there(lat, lon, "not on any of the river maps") for lat, lon in zip(lats, lons)]
    for region, rows in gaugelink.regions.split(np.array(lats, float), np.array(lons, float)).items():
        known = tables.checks()
        known = known[known.region == region].reset_index(drop=True)
        more = pd.DataFrame({"station_id": [f"check {i}" for i in known.index], "latitude": known.lat, "longitude": known.lon})
        table = gaugelink.place(pd.concat([asked.iloc[rows], more], ignore_index=True), region)
        if table.branch_first.iloc[len(rows):].tolist() != known["first"].tolist() or table.branch_last.iloc[len(rows):].tolist() != known["last"].tolist():
            raise RuntimeError("The river map or gaugelink has changed since the tables of riverwhy were made, so its answers would be wrong. Please install the newest riverwhy.")
        for i, row in zip(rows, table.itertuples(index=False)):
            found[i] = _on_piece(lats[i], lons[i], row)
    return found


def _on_piece(lat: float, lon: float, found) -> Place | PlaceError:
    if found.sure == "none":
        return _nothing_there(lat, lon, found.why)
    first, last = int(found.branch_first), int(found.branch_last)
    block = first // tables.BLOCK * tables.BLOCK
    flow = 0.0 if first == last else float(tables.flows(block)[first - block])  # a bit that the map is missing has no flow of its own
    # Where the point lies on its piece isn't known here, so half of the people on that piece count.
    spot = Spot(first, last, float(found.km_to_mouth), 0.5, flow, float(found.drains_km2))
    return Place(f"{lat:g}, {lon:g}", lat, lon, spot, found.sure, float(found.km_to_river), why=found.why)


def _nothing_there(lat: float, lon: float, why: str) -> PlaceError:
    return PlaceError(f"There's no river for the place {lat:g}, {lon:g}: {why}. Please check that the first number is the latitude.")


def larger_river(why: str) -> str:
    """The words of gaugelink about a much larger river next to the one that it chose, or ""."""
    found = re.search(r"a river [\d,]+ times larger is [\d.]+ k?m away", why)
    return found[0] if found else ""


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


"""Looking up measured stations and wastewater plants, by name, by country or near a place."""

from __future__ import annotations

import re
import unicodedata
from difflib import get_close_matches
from functools import cache
from numbers import Real

import numpy as np
import pandas as pd

from . import tables

_LETTERS = str.maketrans({"ł": "l", "ø": "o", "đ": "d", "ð": "d", "þ": "th", "ß": "ss", "æ": "ae", "œ": "oe", "ı": "i"})
_OTHER_NAMES = {
    "usa": "United States", "us": "United States", "united states of america": "United States", "america": "United States",
    "uk": "United Kingdom", "great britain": "United Kingdom", "england": "United Kingdom", "czechia": "Czech Republic",
    "holland": "Netherlands", "the netherlands": "Netherlands", "macedonia": "North Macedonia", "swaziland": "Eswatini", "rsa": "South Africa",
    "ivory coast": "Côte d'Ivoire", "burma": "Myanmar", "drc": "Democratic Republic of the Congo", "viet nam": "Vietnam", "cape verde": "Cabo Verde",
}


class PlaceError(ValueError):
    """A place that riverwhy can't use: not on earth, not on a river, or not in its tables."""


def stations(text: str | None = None, country: str | None = None, *, near=None, within: float = 50) -> pd.DataFrame:
    """Measured stations to choose from, the dirtiest first.

    text       words from the name of the station, usually the river and a town
    country    a country in English
    near       a place as (lat, lon). Then the nearest station comes first
    within     how far from there, in km

    The values are the middle ones of all samples since 2000, in mg/l. If most samples had less than the
    lab can measure, it's that smallest amount. ``dirtier_than`` says how many of 100 stations are cleaner,
    for the substance in ``worst_in``.
    """
    table = tables.stations()
    chosen, away = _choose(table, "stations", text, country, near, within)
    found = measured(chosen)
    if away is None:
        found = found.sort_values("dirtier_than", ascending=False, kind="stable")
    else:
        found = found.assign(km_away=away.round(1).to_numpy())
    return found.reset_index(drop=True)


def measured(chosen: pd.Index) -> pd.DataFrame:
    """Some rows of the table of stations with their middle values, for reading."""
    table, values = tables.stations(), tables.values()
    values = values[values.station.isin(chosen)]
    wide = values.pivot(index="station", columns="substance", values="middle").reindex(index=chosen, columns=list(tables.SUBSTANCES))
    worst = values.sort_values("rank").drop_duplicates("station", keep="last").set_index("station").reindex(chosen)
    each = values.groupby("station")
    return pd.DataFrame({
        "station": table.id[chosen], "name": table.name[chosen], "country": table.country[chosen], "lat": table.lat[chosen], "lon": table.lon[chosen],
        "dirtier_than": worst["rank"], "worst_in": worst.substance, **{name: wide[name] for name in tables.SUBSTANCES},
        "samples": each.samples.max().reindex(chosen), "from": each["from"].min().reindex(chosen), "to": each["to"].max().reindex(chosen),
    }).reset_index(drop=True)


def plants(text: str | None = None, country: str | None = None, *, near=None, within: float = 50) -> pd.DataFrame:
    """Wastewater plants, the largest first. It takes the same words as ``stations``.

    ``estimated`` names the numbers that nobody reported, so that HydroWASTE had to estimate them.
    ``counts`` is False for plants that are closed, planned or not running: they are never counted.
    """
    table = tables.all_plants()
    chosen, away = _choose(table, "plants", text, country, near, within)
    found = _described(table.loc[chosen]).assign(status=table.status[chosen], counts=table.runs[chosen] == 1)
    if away is None:
        found = found.sort_values("people_served", ascending=False, kind="stable")
    else:
        found = found.assign(km_away=away.round(1))
    return found.reset_index(drop=True)


def _described(table: pd.DataFrame) -> pd.DataFrame:
    """Plants with the column names that people see."""
    return pd.DataFrame({
        "plant": table.id, "name": table.name.replace("", "Name not available"), "country": table.country, "lat": table.lat, "lon": table.lon,
        "people_served": table.served, "water_m3_per_day": table.m3, "treatment": table.level.map(tables.LEVELS), "estimated": table.guess,
    })


def check_place(near) -> tuple[float, float]:
    """A place as (lat, lon) in degrees."""
    try:
        lat, lon = near
        good = isinstance(lat, (Real, np.number)) and isinstance(lon, (Real, np.number)) and abs(lat) <= 90 and abs(lon) <= 180
    except (TypeError, ValueError):
        good = False
    if not good:
        raise PlaceError(f"A place is (lat, lon) in degrees, such as (51.25, 22.57), not {near!r}.")
    return float(lat), float(lon)


def km_between(lat, lon, lats, lons) -> np.ndarray:
    """The distance as the crow flies."""
    lat, lon, lats, lons = (np.radians(np.asarray(x, float)) for x in (lat, lon, lats, lons))
    a = np.sin((lats - lat) / 2) ** 2 + np.cos(lat) * np.cos(lats) * np.sin((lons - lon) / 2) ** 2
    return 2 * 6371.0 * np.arcsin(np.sqrt(a))


def country_name(country: str, among) -> str:
    """The name of a country as the tables have it."""
    names = {key(c): c for c in pd.unique(pd.Series(among).dropna())}
    asked = key(country) if isinstance(country, str) else ""
    asked = key(_OTHER_NAMES.get(asked, asked))
    if asked in names:
        return names[asked]
    close = [names[c] for c in get_close_matches(asked, names, n=3, cutoff=0.6)]
    hint = f" Did you mean {' or '.join(close)}?" if close else f" There are {len(names)} countries, such as {', '.join(sorted(names.values())[::max(1, len(names) // 5)])}."
    raise PlaceError(f"There's nothing for the country {country!r}.{hint}")


def key(text: str) -> str:
    """A name in the form in which names are compared: without capitals, accents and signs."""
    text = unicodedata.normalize("NFKD", str(text).casefold().translate(_LETTERS))
    return " ".join(re.sub(r"[\W_]+", " ", "".join(c for c in text if not unicodedata.combining(c))).split())


@cache
def _keys(which: str) -> pd.Series:
    table = {"stations": tables.stations, "plants": tables.all_plants}[which]()
    return " " + table.name.map(key)


def _choose(table, which, text, country, near, within):
    """The rows that fit, and their distance if a place was given: then the nearest comes first."""
    fits = pd.Series(True, table.index)
    if country is not None:
        fits &= table.country == country_name(country, table.country)
    if text is not None:
        for word in key(text).split():
            fits &= _keys(which).str.contains(" " + word, regex=False)
    if near is None:
        return table.index[fits], None
    lat, lon = check_place(near)
    away = pd.Series(km_between(lat, lon, table.lat, table.lon), table.index)
    away = away[fits & (away <= within)].sort_values(kind="stable")
    return away.index, away

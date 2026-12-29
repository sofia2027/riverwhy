"""The tables that travel with the library. ``tools/`` has the scripts that made them.

Everyone gets the same table from these functions, so nothing outside this file changes one.
"""

from __future__ import annotations

import lzma
from functools import cache
from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path(__file__).parent / "data"

#: gaugelink's numbers start at a multiple of this for each of the nine regions of HydroRIVERS.
BLOCK = 10_000_000
REGIONS = ("africa", "europe", "siberia", "asia", "australasia", "south_america", "north_america", "arctic", "greenland")

#: What was measured, and in which unit. For oxygen a low value is bad, for the others a high one.
SUBSTANCES = {
    "ammonium": "mg/l of nitrogen",
    "phosphorus": "mg/l",
    "BOD": "mg/l of oxygen",
    "nitrate": "mg/l of nitrogen",
    "oxygen": "mg/l",
}
LEVELS = {1: "primary", 2: "secondary", 3: "advanced"}

# The people and the average flow of a river piece are kept in one byte each, as a power of these numbers.
_PEOPLE_STEP = 1.07
_FLOW_STEP, _LEAST_FLOW = 1.08, 0.001


@cache
def all_plants() -> pd.DataFrame:
    """Every plant of HydroWASTE, with its nearest river. Those that don't run have ``runs`` 0."""
    table = pd.read_csv(DATA / "plants.csv.xz", keep_default_na=False, na_values=[""], dtype={"name": str})
    return table.assign(guess=table.guess.fillna(""), name=table.name.fillna(""))


@cache
def plants() -> pd.DataFrame:
    """The plants that count: they run, and there is a river. Sorted by the number of their river piece."""
    table = all_plants()
    return table[(table.runs == 1) & (table["first"] >= 0)].reset_index(drop=True)


@cache
def stations() -> pd.DataFrame:
    """The measured stations of GRQA that are on a river. The index is what ``values`` and ``pairs`` point to."""
    table = pd.read_csv(DATA / "stations.csv.xz", keep_default_na=False, na_values=[""], dtype={"name": str})
    return table.assign(name=table.name.fillna(""), river=table.river.fillna(""))


@cache
def values() -> pd.DataFrame:
    """What was measured at the stations since 2000, one row per station and substance."""
    return pd.read_csv(DATA / "values.csv.xz")


@cache
def pairs() -> pd.DataFrame:
    """Every station and the next one up its river, with their middle values.

    With ``same_years`` 1 they are those of the years that both have, which are in ``from`` and ``to``.
    With 0 they have none in common. Then each has all its samples, and the years are those of the upper one.
    """
    return pd.read_csv(DATA / "pairs.csv.xz")


@cache
def checks() -> pd.DataFrame:
    """Three points on large rivers of each map, with their numbers. A map with other numbers doesn't fit these tables."""
    return pd.read_csv(DATA / "checks.csv")


@cache
def splits() -> pd.DataFrame:
    """Where a river divides: the point where the branch leaves, and where it starts on the map."""
    return pd.read_csv(DATA / "splits.csv")


@cache
def ranks() -> pd.DataFrame:
    """Of each substance the values below which 0, 0.5, 1 … 100 of 100 stations lie."""
    return pd.read_csv(DATA / "ranks.csv")


@cache
def chances() -> pd.DataFrame:
    """Of all stations with at least ``litres_from`` litres of river water a day for each person above: how many are dirty?"""
    return pd.read_csv(DATA / "chances.csv")


@cache
def limits() -> pd.DataFrame:
    """How much worse the water gets by chance: nine of ten steps without a plant in between are smaller.

    ``other_years`` is the same for two stations that were measured in different years.
    """
    return pd.read_csv(DATA / "limits.csv").set_index("substance")


@cache
def people(block: int) -> np.ndarray:
    """The people on the land of every river piece of a region, in the order of gaugelink's numbers."""
    code = _codes("people", block)
    return np.where(code == 0, 0.0, _PEOPLE_STEP ** (code - 1))


@cache
def flows(block: int) -> np.ndarray:
    """The average flow of every river piece of a region in m³/s, in the same order. It's exact to 4%."""
    code = _codes("flow", block)
    return np.where(code == 0, 0.0, _LEAST_FLOW * _FLOW_STEP ** (code - 1))


def _codes(what: str, block: int) -> np.ndarray:
    region = REGIONS[block // BLOCK - 1]
    return np.frombuffer(lzma.decompress((DATA / f"{what}_{region}.xz").read_bytes()), "u1").astype(float)

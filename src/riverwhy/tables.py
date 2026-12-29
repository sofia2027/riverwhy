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

_STEP = 1.07  # the people of a river piece are kept as a power of this number, in one byte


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
    return table.assign(name=table.name.fillna(""))


@cache
def values() -> pd.DataFrame:
    """What was measured at the stations since 2000, one row per station and substance."""
    return pd.read_csv(DATA / "values.csv.xz")


@cache
def pairs() -> pd.DataFrame:
    """Two neighbouring stations on a river, with their middle values in the years that both have."""
    return pd.read_csv(DATA / "pairs.csv.xz")


@cache
def splits() -> pd.DataFrame:
    """Where a river divides: the point where the branch leaves, and where it starts on the map."""
    return pd.read_csv(DATA / "splits.csv")


@cache
def ranks() -> pd.DataFrame:
    """Of each substance the values below which 0, 0.5, 1 … 100 of 100 stations lie."""
    return pd.read_csv(DATA / "ranks.csv")


@cache
def people(block: int) -> np.ndarray:
    """The people on the land of every river piece of a region, in the order of gaugelink's numbers."""
    region = REGIONS[block // BLOCK - 1]
    code = np.frombuffer(lzma.decompress((DATA / f"people_{region}.xz").read_bytes()), "u1")
    return np.where(code == 0, 0.0, _STEP ** (code.astype(float) - 1))

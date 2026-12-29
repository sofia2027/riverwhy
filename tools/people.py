"""Step 4: the people of 2025, each square of 1 km with its nearest piece of river.

    python tools/people.py <data folder> [region ...]

waterneed reads the squares of GHSL from the European Commission. The first run keeps them in squares.npz.
It writes people_<region>.parquet. A square near the border of two maps is in both. pack.py sorts that out,
and it also decides how far away a river may be.
"""

import sys
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import pyhydrosheds
import shapely
from waterneed import population, projection

STRIP = 2.0  # degrees of latitude in one go. In such a strip a degree of longitude has nearly the same length
FAR = 0.5  # degrees, about 55 km
KM = 111.195  # in one degree of latitude


def squares(data: Path) -> dict[str, np.ndarray]:
    """The number of each square with people (row times width plus column), where its middle is, and how many live there."""
    kept = data / "squares.npz"
    if kept.exists():
        return dict(np.load(kept))
    ghsl, size = population._file(1000, 2025), population.TILE
    ghsl.look_up(range(ghsl.down))
    wide, high = ghsl._one(256), ghsl._one(257)

    def one(tile: tuple[int, int]) -> tuple[np.ndarray, np.ndarray]:
        column, row = tile
        people = np.frombuffer(zlib.decompress(ghsl.packed(column, row)), "<f8").reshape(size, size)[: high - row * size, : wide - column * size]
        y, x = np.nonzero(people > 0.05)
        return (y + row * size) * wide + x + column * size, people[y, x].astype("f4")

    tiles = [(column, row) for row in range(ghsl.down) for column in range(ghsl.across) if ghsl.lists[row][1][column]]
    with ThreadPoolExecutor(8) as pool:
        found = list(pool.map(one, tiles))
    square, people = np.concatenate([s for s, _ in found]), np.concatenate([p for _, p in found])
    order = np.argsort(square)
    square, people = square[order], people[order]
    lon, lat = projection.to_lonlat(-18_041_000 + (square % wide + 0.5) * 1000, 9_000_000 - (square // wide + 0.5) * 1000)
    table = {"square": square, "lat": lat.astype("f4"), "lon": lon.astype("f4"), "people": people}
    np.savez(kept, **table)
    print(f"{len(square):,} squares with {people.sum():,.0f} people", flush=True)
    return table


def nearest(region: str, table: dict[str, np.ndarray]) -> pd.DataFrame:
    lines = pyhydrosheds.rivers(region, progress=False).geometry.to_numpy()
    bounds = shapely.bounds(lines)
    west, south, east, north = shapely.total_bounds(lines)
    box = (table["lon"] > west - FAR) & (table["lon"] < east + FAR) & (table["lat"] > south - FAR) & (table["lat"] < north + FAR)
    square, lat, lon, people = (table[c][box] for c in ("square", "lat", "lon", "people"))
    lat, lon = lat.astype(float), lon.astype(float)
    piece, km = np.full(len(square), -1, "i4"), np.full(len(square), np.inf, "f4")
    for low in np.arange(np.floor(south) - 1, north + 1, STRIP):
        points = np.flatnonzero((lat >= low) & (lat < low + STRIP))
        around = np.flatnonzero((bounds[:, 3] > low - FAR) & (bounds[:, 1] < low + STRIP + FAR))
        if not len(points) or not len(around):
            continue
        shrink = np.cos(np.radians(low + STRIP / 2))
        xy, line = shapely.get_coordinates(lines[around], return_index=True)
        xy[:, 0] *= shrink
        tree = shapely.STRtree(shapely.linestrings(xy, indices=line))
        (point, found), far = tree.query_nearest(shapely.points(lon[points] * shrink, lat[points]), max_distance=FAR, return_distance=True, all_matches=False)
        piece[points[point]], km[points[point]] = around[found], far * KM
    ok = piece >= 0
    print(f"{region}: {people[ok].sum():,.0f} people in {ok.sum():,} squares", flush=True)
    return pd.DataFrame({"square": square[ok], "piece": piece[ok], "km": km[ok], "who": people[ok]})


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    everyone = squares(folder)
    for name in sys.argv[2:] or pyhydrosheds.REGIONS:
        nearest(name, everyone).to_parquet(folder / f"people_{name}.parquet", index=False)

"""What lies above a place on a river: plants, people and water.

gaugelink gives every piece of the river map a number, ``first``. Everything that flows to a piece
has a number between its ``first`` and its ``last``. So what lies above a place is found with one
comparison, without walking up the river.

The map has no splits. Where a river divides, one of the branches starts there as a small stream of
its own. gaugelink knows 109 of these places. Here a branch gets all that lies above its split.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from . import tables


@dataclass(frozen=True)
class Spot:
    """A place on a river, in the numbers of gaugelink.

    ``km`` is the way along the river to its end on the map. ``along`` is where the place lies on
    its piece of river: 0 at the upper end, 1 at the lower. ``flow`` is the average water of the
    piece in m³/s, ``drains`` the land above the place in km².
    """

    first: int
    last: int
    km: float
    along: float
    flow: float
    drains: float = float("nan")

    def has_above(self, first, km):
        """Whether something at ``km`` on the piece ``first`` lies above this place."""
        inside = (self.first < np.asarray(first)) & (np.asarray(first) < self.last)
        return inside | ((np.asarray(first) == self.first) & (np.asarray(km) > self.km))


def points(spot: Spot) -> list[tuple[Spot, float]]:
    """The place itself, and every point where a branch above it leaves another river.

    With each point comes the way from the place up to it, in km.
    """
    splits = tables.splits()
    found, todo = [], [(spot, 0.0)]
    while todo:
        here, up = todo.pop(0)
        if any(here == there for there, _ in found):
            continue
        found.append((here, up))
        for s in splits[here.has_above(splits.starts, splits.starts_km)].itertuples():
            point = Spot(int(s.first), int(s.last), s.km, s.along, s.flow, s.drains)
            todo.append((point, up + s.starts_km - here.km))
    return found


def widest(spot: Spot) -> list[Spot]:
    """The same points without those that lie above another one, so that nothing counts twice."""
    found = [point for point, _ in points(spot)]
    return [p for p in found if not any(q.has_above(p.first, p.km) for q in found)]


def plants(spot: Spot) -> pd.DataFrame:
    """The plants above a place, the nearest first. ``km_up`` is the way along the river."""
    table = tables.plants()
    first, km = table["first"].to_numpy(), table["km"].to_numpy(float)
    rows, ways = [], []
    for point, up in points(spot):
        a, b = np.searchsorted(first, [point.first, max(point.last, point.first + 1)])
        above = np.arange(a, b)[point.has_above(first[a:b], km[a:b])]
        rows.append(above)
        ways.append(up + km[above] - point.km)
    found = table.iloc[np.concatenate(rows)].assign(km_up=np.concatenate(ways))
    found = found.sort_values("km_up", kind="stable").drop_duplicates("id")
    return found.reset_index(drop=True)


def people(spot: Spot) -> float:
    """How many people live on the land that drains to a place."""
    count = 0.0
    for point in widest(spot):
        block = point.first // tables.BLOCK * tables.BLOCK
        living = tables.people(block)
        a, b = point.first - block, point.last - block
        if b > a:  # not on a bit that the map is missing, which has no land of its own
            count += point.along * float(living[a]) + float(living[a + 1 : b].sum())
    return count


def flow(spot: Spot) -> float:
    """The average water at a place in m³/s.

    A branch of a river comes with all the water above its split, because the map doesn't say how
    the water divides. That is right for the share of wastewater, which is the same in all branches.
    """
    return float(sum(point.flow for point in widest(spot)))

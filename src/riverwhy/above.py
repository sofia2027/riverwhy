"""What lies above a place on a river: plants, people and water.

gaugelink gives every piece of the river map a number, ``first``. Everything that flows to a piece
has a number between its ``first`` and its ``last``. So what lies above a place is found with one
comparison, without walking up the river.

The map has no splits. Where a river divides, one of the branches starts there as a small stream of
its own. gaugelink knows 109 of these places. Here a branch gets all that lies above its split.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import tables

#: The list says where a plant stands, and not where its pipe ends. If the map puts a plant right below a station, the
#: water at this station is clearly worse three times as often as usual. So the pipe often ends above it, and the plant
#: counts. From 250 m on there's no such difference (see tools/README.md).
BESIDE_KM = 0.25
_AROUND_KM = 2.0  # in a straight line. Further away it's another river with an equally long way to the sea
_LARGER = 2.0  # a plant on a river with more than so many times the water doesn't put it into this one


@dataclass(frozen=True)
class Spot:
    """A place on a river, in the numbers of gaugelink.

    ``km`` is the way along the river to its end on the map. ``along`` is where the place lies on
    its piece of river: 0 at the upper end, 1 at the lower. ``flow`` is the average water of the
    piece in m³/s, ``drains`` the land above the place in km². With ``lat`` and ``lon`` the plants
    right next to the place count as well.
    """

    first: int
    last: int
    km: float
    along: float
    flow: float
    drains: float = float("nan")
    lat: float = field(default=float("nan"), compare=False)
    lon: float = field(default=float("nan"), compare=False)

    def has_above(self, first, km):
        """Whether something at ``km`` on the piece ``first`` lies above this place."""
        inside = (self.first < np.asarray(first)) & (np.asarray(first) < self.last)
        return inside | ((np.asarray(first) == self.first) & (np.asarray(km) > self.km))


def points(spot: Spot) -> list[tuple[Spot, float]]:
    """The place itself, and every point where a branch above it leaves another river.

    With each point comes the way from the place up to it, in km.
    """
    splits = tables.splits()
    starts, starts_km = splits.starts.to_numpy(), splits.starts_km.to_numpy()
    found, todo = [], [(spot, 0.0)]
    while todo:
        here, up = todo.pop(0)
        if any(here == there for there, _ in found):
            continue
        found.append((here, up))
        for row in np.flatnonzero(here.has_above(starts, starts_km)):
            s = splits.iloc[row]
            point = Spot(int(s["first"]), int(s["last"]), float(s.km), float(s.along), float(s.flow), float(s.drains))
            todo.append((point, up + float(s.starts_km) - here.km))
    return found


def widest(found: list[tuple[Spot, float]]) -> list[Spot]:
    """The same points without those that lie above another one, so that nothing counts twice."""
    if len(found) == 1:
        return [found[0][0]]
    return [p for p, _ in found if not any(q.has_above(p.first, p.km) for q, _ in found)]


def beside(spot: Spot) -> np.ndarray:
    """The rows of the plants that the map puts right below a place."""
    if not np.isfinite(spot.lat):
        return np.array([], dtype=int)
    table = tables.plants()
    first, km, lat, lon, flow = (table[c].to_numpy() for c in ("first", "km", "lat", "lon", "flow"))
    block = spot.first // tables.BLOCK * tables.BLOCK
    a, b = np.searchsorted(first, [block, block + tables.BLOCK])
    rows = a + np.flatnonzero((km[a:b] <= spot.km) & (km[a:b] > spot.km - BESIDE_KM))
    away = 6371 * np.hypot(np.radians(lat[rows] - spot.lat), np.radians(lon[rows] - spot.lon) * np.cos(np.radians(spot.lat)))
    return rows[(away <= _AROUND_KM) & (flow[rows] <= _LARGER * spot.flow) & ~spot.has_above(first[rows], km[rows])]


def _rows(found: list[tuple[Spot, float]], with_beside: bool = True) -> tuple[np.ndarray, np.ndarray]:
    """The plants above some points as rows of the table, and the way up to each of them in km."""
    table = tables.plants()
    first, km = table["first"].to_numpy(), table["km"].to_numpy()
    next_to_it = beside(found[0][0]) if with_beside else np.array([], dtype=int)
    rows, ways = [next_to_it], [np.zeros(len(next_to_it))]
    for point, up in found:
        a, b = np.searchsorted(first, [point.first, max(point.last, point.first + 1)])
        above = np.arange(a, b)[point.has_above(first[a:b], km[a:b])]
        rows.append(above)
        ways.append(up + km[above] - point.km)
    rows, ways = np.concatenate(rows), np.concatenate(ways)
    nearest = np.argsort(ways, kind="stable")
    rows, ways = rows[nearest], ways[nearest]
    if len(found) > 1:  # a plant that is above in two ways counts once
        once = np.sort(np.unique(rows, return_index=True)[1])
        rows, ways = rows[once], ways[once]
    return rows, ways


def plants(spot: Spot) -> pd.DataFrame:
    """The plants above a place, the nearest first. ``km_up`` is the way along the river."""
    rows, ways = _rows(points(spot))
    return tables.plants().iloc[rows].assign(km_up=ways).reset_index(drop=True)


def between(lower: Spot, upper: Spot) -> pd.DataFrame:
    """The plants above the lower place that aren't above the upper one. One right next to either of them counts."""
    table = plants(lower)
    return table[~table.id.isin(tables.plants().id.iloc[_rows(points(upper), with_beside=False)[0]])]


def people(spot: Spot) -> float:
    """How many people live on the land that drains to a place."""
    return _people(widest(points(spot)))


def _people(found: list[Spot]) -> float:
    count = 0.0
    for point in found:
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
    return float(sum(point.flow for point in widest(points(spot))))


def branch(spot: Spot) -> tuple[str, str] | None:
    """The names of the branch and of its river, for a place that gets water from a split above it."""
    splits, found = tables.splits(), widest(points(spot))
    for row in np.flatnonzero(spot.has_above(splits.starts.to_numpy(), splits.starts_km.to_numpy())):
        s = splits.iloc[row]
        if any(p.first == s["first"] and p.km == s.km for p in found):
            return s.branch, s.river
    return None


@dataclass(frozen=True)
class Sums:
    """All that lies above a place, added up."""

    plants: int
    served: float
    m3: float  #: the water of the plants, m³ per day
    people: float
    flow: float  #: the average water of the river, m³/s

    @property
    def waste(self) -> float:
        """The water of the plants in m³/s."""
        return self.m3 / 86400

    @property
    def share(self) -> float:
        """The part of the river that comes out of wastewater plants, 0 to 1.

        The flow of the river map is the natural one. The water of the plants comes on top of it,
        because most of it was taken from somewhere else: from the ground, from lakes or from other rivers.
        """
        return self.waste / (self.waste + self.flow) if self.waste else 0.0

    @property
    def litres_per_person(self) -> float:
        """How much river water there is for each person above, in litres per day.

        These are the people who live above, or those on the plants above if the list has more of them.
        Then a plant cleans the water of people who live elsewhere, but it comes out here.
        """
        people = max(self.people, self.served)
        return (self.waste + self.flow) * 86.4e6 / people if people else float("inf")


def sums(spot: Spot) -> Sums:
    """The same as ``plants``, ``people`` and ``flow``, but only added up. Made for many places."""
    found = points(spot)
    (rows, _), wide = _rows(found), widest(found)
    table = tables.plants()
    served, m3 = table.served.to_numpy()[rows].sum(), table.m3.to_numpy()[rows].sum()
    return Sums(len(rows), float(served), float(m3), float(_people(wide)), float(sum(point.flow for point in wide)))

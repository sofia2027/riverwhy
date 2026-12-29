"""The answer to "why is this river dirty?": the facts as tables, and in words."""

from __future__ import annotations

from numbers import Real

import numpy as np
import pandas as pd

from . import above, flows, places, reasons, tables
from .finding import _described

SMALL_LAND = 100  # km². Above smaller streams the number of people is rough


def why(place, *, river: str | None = None, area_km2: float | None = None, measured: dict | None = None, flow=None, date=None) -> Why:
    """Why is this river dirty? What lies above a place, and whether it explains the water there.

    place       the id or the name of a measured station, or any place as (lat, lon)
    river       the name of the river, which helps to find the right one near a place
    area_km2    the land that drains to the place, if you know it. It helps as well
    measured    your own values in mg/l, such as {"ammonium": 0.4, "phosphorus": 0.2}
    flow        the flow of a day in m³/s: a number, a pandas Series of days or a record of regauge
    date        a day such as "2023-03-15". Then regauge estimates the flow of that day

    ``print`` shows the answer in words. ``help(riverwhy.Why)`` lists what else is in it.
    """
    if flow is not None and date is not None:
        raise ValueError("Please give flow= or date=, not both.")
    if measured is not None:
        measured = _own_values(measured)
    if flow is not None:
        flow = flows.read(flow)
    found = places.find(place, river=river, area_km2=area_km2)
    when = None
    if date is not None:
        flow = flows.on(date, found.lat, found.lon, found.spot.drains)
        when = f"{pd.Timestamp(date):%Y-%m-%d}"
    return Why(found, _archive(found) if measured is None else measured, flow, when)


def _archive(place: places.Place) -> pd.DataFrame:
    """What the archive has for this station, in the form of the table ``Why.water``."""
    v = tables.values()
    v = v[v.station == (-1 if place.station is None else place.station)]
    return pd.DataFrame({"substance": v.substance, "middle": v.middle, "worst": v.worst, "dirtier_than": v["rank"], "samples": v.samples, "from": v["from"], "to": v["to"]})


def _own_values(measured) -> pd.DataFrame:
    """Someone's own values, compared with all stations of the archive."""
    names = {name.casefold(): name for name in tables.SUBSTANCES}
    if not isinstance(measured, dict) or not measured:
        raise TypeError(f'measured= looks like {{"ammonium": 0.4}}, in mg/l. It takes {", ".join(tables.SUBSTANCES)}.')
    rows = []
    for name, value in measured.items():
        if not isinstance(name, str) or name.casefold() not in names:
            raise ValueError(f"There's nothing to compare {name!r} with. The archive has {', '.join(tables.SUBSTANCES)}.")
        if isinstance(value, bool) or not isinstance(value, (Real, np.number)) or not 0 <= value < float("inf"):
            raise ValueError(f"A value of {names[name.casefold()]} is a number in mg/l, not {value!r}. It takes {', '.join(tables.SUBSTANCES)}.")
        rows.append((names[name.casefold()], float(value), reasons.rank(names[name.casefold()], float(value))))
    return pd.DataFrame(rows, columns=["substance", "middle", "dirtier_than"]).assign(worst=np.nan, samples=0, **{"from": 0, "to": 0})


class Why:
    """What lies above a place on a river, and whether it explains the water there. ``print`` shows it in words.

    name, lat, lon      the place, and how sure it is that this is its river (``sure``: high, middle, low)
    larger_river        words about a much larger river next to it, or "". You may have meant that one
    land_km2, flow      the land above it, and the average flow in m³/s
    people              how many people live above it
    served              how many people the plants above it serve, as HydroWASTE lists them
    without_plant       the people above who aren't on a listed plant
    share               of 100 litres in the river, how many come out of plants on an average day
    litres_per_person   the river's water on an average day for each person who lives above
    plants              the plants above, the nearest first
    water               what was measured here, the worst first
    stations            measured stations on the same river, above and below
    reason              people, partly people, not people, nitrate, clean or not measured
    share_that_day      the same as ``share`` for the flow or the date you gave
    notes               what to be careful with
    """

    def __init__(self, place: places.Place, water: pd.DataFrame, flow=None, when: str | None = None):
        self._place, self._when = place, when
        self.name, self.lat, self.lon, self.sure, self.km_to_river = place.name, place.lat, place.lon, place.sure, place.km_to_river
        self.larger_river = places.larger_river(place.why)
        sums = self._sums = above.sums(place.spot)
        self.land_km2, self.flow = place.spot.drains, sums.flow
        self.people, self.served = int(round(sums.people)), int(round(sums.served))
        self.without_plant = max(self.people - self.served, 0)
        self.share, self.litres_per_person = 100 * sums.share, sums.litres_per_person
        self.water = water.sort_values("dirtier_than", ascending=False, kind="stable").reset_index(drop=True)
        found = above.plants(place.spot)
        self._sea = found.name[found.sea == 1].tolist()
        self.plants = _described(found).assign(share=found.m3 / 86400 / max(sums.flow + sums.waste, 1e-9) * 100)
        self.plants.insert(3, "km_up", found.km_up.round(1))
        self.reason, self._alike = reasons.judge(self.water, self.litres_per_person)
        self._branch = above.branch(place.spot)
        self.flow_that_day = flow
        self.share_that_day = None if flow is None or self._branch else self.share_on(flow)

    def share_on(self, flow):
        """Of 100 litres in the river, how many come out of plants when the river carries ``flow``?

        ``flow`` is the measured flow at this place in m³/s: a number, a pandas Series with one value per day, or a
        record of regauge. The plants count with their average water, because nobody publishes it day by day.
        """
        if self._branch:
            raise ValueError(f"This place is on the {self._branch[0]}, a branch of the {self._branch[1]}. How much of the plants' water takes this branch isn't known, so a flow of the branch can't be used.")
        flow = flows.read(flow)
        waste = self._sums.waste
        if isinstance(flow, pd.Series):
            return (100 * waste / flow.where(flow > 0)).clip(upper=100).where(flow != 0, 100.0 if waste else 0.0).where(flow.notna())
        return min(100 * waste / flow, 100.0) if flow else (100.0 if waste else 0.0)

    def per_day(self, per_litre: float, unit: str | None = None, flow: float | None = None) -> float:
        """How much flows past in a day, if a litre of water has ``per_litre`` of it.

        per_litre    such as 3 pieces of plastic per litre: the answer is pieces per day
        unit         with "mg" or "µg" the answer is in kg per day
        flow         the flow of the day in m³/s. Without it, the average one
        """
        kg = {None: 1.0, "mg": 1e-6, "µg": 1e-9, "ug": 1e-9}
        if unit not in kg:
            raise ValueError(f'unit is "mg" or "µg", or nothing for things that are counted, not {unit!r}.')
        if flow is None:
            if self._branch:
                raise ValueError(f"The average flow of the {self._branch[0]} alone isn't on the map. Please give it with flow=, in m³/s.")
            flow = self.flow
        return per_litre * 1000 * 86400 * flows.read(flow) * kg[unit]

    @property
    def stations(self) -> pd.DataFrame:
        """Measured stations on the same river within 100 km. ``km`` is the way along the river."""
        return reasons.neighbours(self._place)

    @property
    def notes(self) -> tuple[str, ...]:
        return tuple(self._notes())

    def to_csv(self, path) -> None:
        """Write the plants above this place to a file that Excel opens as well."""
        self.plants.to_csv(path, index=False, encoding="utf-8-sig")

    def __repr__(self) -> str:
        parts = [self._title(), self._how_dirty(), self._above(), self._where(), self._why(), "\n".join(f"Note: {n}" for n in self.notes),
                 "Not looked at: fields, farm animals, industry and mines."]
        return "\n\n".join(p for p in parts if p)

    # The parts of the text, in this order.

    def _title(self) -> str:
        if self._place.station is None:
            lines = [self.name, f"on a river that is {distance(self.km_to_river)} away and has {many(self.land_km2)} km² of land"]
            if self.larger_river:
                lines += [f"{self.larger_river[0].upper()}{self.larger_river[1:]}. If you mean that one, move the point onto it,", "or help with the name of the river (river=) or the size of its land (area_km2=)."]
            return "\n".join(lines)
        return f"{self.name}\nstation {tables.stations().id[self._place.station]}, at {self.lat:g}, {self.lon:g}"

    def _how_dirty(self) -> str:
        lines = ["How dirty is it?"]
        if self.water.empty:
            return "\n".join([*lines, "  The archive has no measurements for this place."])
        for substance, middle, rank, samples, first, last in self.water[["substance", "middle", "dirtier_than", "samples", "from", "to"]].itertuples(index=False):
            when = f"   {samples:,} samples, {reasons.years(first, last)}" if samples else "   your value"
            lines.append(f"  {substance:<11}{short(middle) + ' mg/l':<12} {_dirtier(rank)}{when}")
        return "\n".join(lines)

    def _above(self) -> str:
        lines = ["What is above it?"]
        lives = f"{many(self.people)} people live" if self.people != 1 else "1 person lives"
        lines.append(f"  {many(self.land_km2)} km² of land, where {lives if self.people else 'nobody lives'}.")
        n = len(self.plants)
        if n:
            largest = self.plants.loc[self.plants.water_m3_per_day.idxmax()]
            lines.append(f"  {n:,} wastewater {_s(n, 'plant')} for {many(self.served)} people. On an average day {_of_100(self.share)} in the river {'comes' if self.share < 0.1 else 'come'} out of {'it' if n == 1 else 'them'}.")
            lines.append(f"  {'It is' if n == 1 else 'The largest is'} {places.readable(largest['name'])}: {many(largest.people_served)} people, {distance(largest.km_up)} up the river.")
        else:
            lines.append("  No wastewater plant is listed there.")
        if self.without_plant and n:
            lines.append(f"  {many(self.without_plant)} people above aren't on a listed plant.")
        if self.people:
            lines.append(f"  For each person who lives above, the river has {many(self.litres_per_person, 2)} litres of water on an average day.")
        lines += self._that_day()
        return "\n".join(lines)

    def _that_day(self) -> list[str]:
        if self.share_that_day is None:
            return []
        if isinstance(self.share_that_day, pd.Series):
            known = self.share_that_day.dropna()
            if known.empty:
                return []
            return [f"  With your {len(known):,} days of flow: {_of_100(known.median())} on the middle day, {_of_100(known.quantile(0.9), litres=False)} or more on the driest tenth of days."]
        day = f"On {self._when} the river carried about {short(self.flow_that_day)} m³/s, estimated by regauge. Then it was" if self._when else f"On the day with {short(self.flow_that_day)} m³/s it was"
        return [f"  {day} {_of_100(self.share_that_day)}."]

    def _where(self) -> str:
        s = reasons.step(self._place, self.water)
        if s is None:
            return ""
        what, up = "Where does it get worse?", f"{s.name} ({distance(s.km)} up)"
        if not s.worse:
            stations = "At the next station up the river" if s.passed == 1 else f"At all {s.passed} stations up the river"
            return f"{what}\n  {stations}, as far as {up}, {s.substance} is about as {'low' if s.substance == 'oxygen' else 'high'}. So the reason lies further up."
        much = _times(s.times, s.substance)
        if s.below_id is None or s.below_km == 0:
            years = f"in the same years ({s.years})" if s.same_years else f"in {s.years}"
            lines = [f"  {distance(s.km)} up, at {s.name}, {s.substance} was {short(s.there)} mg/l {years}. Here it {'was' if self.water.samples.iloc[0] else 'is'} {short(s.here)}{much}."]
        else:
            verb = "fell" if s.substance == "oxygen" else "rose"
            lines = [f"  Between {up} and {s.below} ({distance(s.below_km)} up), {s.substance} {verb} from {short(s.there)} to {short(s.here)} mg/l ({s.years}){much}."]
        n = len(s.plants)
        if n:
            largest = s.plants.loc[s.plants.m3.idxmax()]
            lines.append(f"  In between: {n:,} {_s(n, 'plant')}, {'' if n == 1 else 'the largest is '}{places.readable(largest['name'])} for {many(largest.served)} people.")
        else:
            lines.append("  There's no listed plant in between" + (f", but {many(s.people)} people live there." if s.people >= 0.5 else "."))
        if s.below_id is not None and s.below_km > 0:
            lines.append(f'  To see that place: riverwhy.why("{s.below_id}")')
        return "\n".join([what, *lines])

    def _why(self) -> str:
        return "\n".join(["Why?", *(f"  {line}" for line in reasons.words(self.reason, self._alike, self.water, self.people))])

    def _notes(self):
        if self.sure == "low":
            yield f"It isn't sure that this is the right river. The place is {distance(self.km_to_river)} from it."
        if self._branch:
            yield f"This is the {self._branch[0]}, a branch of the {self._branch[1]}. All that lies above the split counts, because every branch gets the same mix of water."
            if self.flow_that_day is not None:
                yield "The flow you gave isn't used: how much of the plants' water takes this branch isn't known."
        elif isinstance(self.flow_that_day, float) and self.flow_that_day < self._sums.waste:
            yield "On that day the river carried less than the plants above put out on average. Some of their water is used again, soaks away or was less that day."
        if self.served > 1.1 * self.people and self.people:
            yield "The plants are listed with more people than live above. In Europe the list also counts industry and visitors as people, and some plants clean the water of another valley."
        if self._sea:
            names = [places.readable(n) for n in self._sea]
            yield f"{_list(names)} {'lies' if len(names) == 1 else 'lie'} close to the sea or a large lake. {'Its' if len(names) == 1 else 'Their'} water may go there instead."
        if self.land_km2 < SMALL_LAND and self.people:
            yield "For a stream with so little land, the number of people is rough."
        if not len(self.plants) and self.people > 10_000:
            yield "The list of plants has gaps, above all in Africa and Asia. No listed plant doesn't always mean no plant."


def many(number: float, digits: int = 3) -> str:
    """A large number for reading: 583,876 becomes 584,000."""
    if number == float("inf"):
        return "endless"
    if abs(number) >= 10**digits:
        step = 10 ** (int(np.floor(np.log10(abs(number)))) - digits + 1)
        number = round(number / step) * step
    return f"{number:,.0f}"


def short(number: float) -> str:
    """A small number for reading: 0.4165 becomes 0.42."""
    if number == 0:
        return "0"
    digits = max(0, 1 - int(np.floor(np.log10(abs(number)))))
    text = f"{number:,.{digits}f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def distance(km: float) -> str:
    return f"{round(1000 * km, -1):.0f} m" if km < 0.95 else f"{km:.1f} km" if km < 9.95 else f"{km:,.0f} km"


def _of_100(share: float, litres: bool = True) -> str:
    """A percentage in words that need no explanation."""
    if share < 0.1:
        return "less than 0.1 of every 100 litres" if litres else "less than 0.1"
    number = f"{share:.0f}" if share >= 9.95 else f"{share:.1f}".removesuffix(".0")
    return f"{number} of every 100 litres" if litres else number


def _dirtier(rank: float) -> str:
    n = int(round(rank))
    return f"{'dirtier than all stations' if n >= 100 else f'dirtier than {n} of 100 stations':<30}"


def _times(times: float, substance: str) -> str:
    if substance == "oxygen":
        return f", {short(100 - 100 / times)}% less"
    return ", more than 100 times as much" if times > 100 else f", {short(times)} times as much"


def _s(n: int, word: str) -> str:
    return word if n == 1 else word + "s"


def _list(names: list[str], most: int = 3) -> str:
    if len(names) > most:
        return f"{', '.join(names[:most])} and {len(names) - most} more plants"
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"

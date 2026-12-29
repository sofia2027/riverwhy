"""Does a freshly installed riverwhy work? Run it in an empty environment, without the tests.

It loads no river map, because GitHub runs it too, and HydroSHEDS doesn't send its maps to GitHub's computers.
The tests with the maps are `pytest -m network`.
"""

from importlib.metadata import version

import gaugelink

import riverwhy as rw

assert rw.__version__ == version("riverwhy"), "update __version__ in __init__.py"

answer = rw.why("GEMSTAT:IND00611")  # the Yamuna below Delhi
print(answer)
assert answer.people > 30_000_000 and len(answer.plants) > 40 and answer.reason == "people"
assert len(answer.stations) > 2 and answer.per_day(3) > 1e9

table = rw.worse("South Africa")
print(table[["name_above", "name_below", "times", "largest_plant", "sure"]].head())
assert len(table) > 10 and "Baviaanspoort" in set(table.largest_plant)

assert len(rw.stations(country="Poland")) > 1000 and len(rw.plants(near=(52.2, 21.0), within=50)) > 5
assert rw.add(rw.stations(country="Bulgaria").head()).plants.notna().all()
assert "HydroSHEDS" in rw.citation()

assert callable(gaugelink.place) and callable(gaugelink.regions.split)  # they find the river for a place of your own
for wrong in ("no such station", (95.0, 10.0)):
    try:
        rw.why(wrong)
    except rw.PlaceError as error:
        print(error)
    else:
        raise AssertionError(f"{wrong} is no place on a river")

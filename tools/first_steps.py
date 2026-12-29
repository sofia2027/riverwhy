"""Does a freshly installed riverwhy work? Run it in an empty environment, without the tests."""

from importlib.metadata import version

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

try:
    rw.why((0.0, -30.0))
except rw.PlaceError as error:  # the Atlantic: gaugelink is asked, but no map has to be loaded
    print(error)
else:
    raise AssertionError("there is no river in the Atlantic")

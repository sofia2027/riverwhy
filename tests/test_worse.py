"""worse(), add() and citation(). All numbers follow from toy.py."""

import pandas as pd
import pytest
import toy

import riverwhy as rw
from riverwhy import finding, places, tables


def test_where_plants_lie_in_between_and_the_water_gets_worse(river):
    table = rw.worse("Toyland")
    assert table.station_above.tolist() == ["TOY:top"]
    r = table.iloc[0]
    assert (r.station_below, r.name_below, r.country, r.km) == ("TOY:mid", "TOY - BELOW TOWN", "Toyland", 14.0)
    assert (r.substance, r.above, r.below, r.times, r.years) == ("ammonium", 0.05, 1.2, pytest.approx(24), "2016 to 2019")
    assert (r.plants, r.largest_plant, r.people_served) == (3, "Mid", 30_000)
    assert r.dirtier_than > 90
    waste = 9547.2 / 86400
    assert r.share_added == pytest.approx(100 * waste / (6 + waste), abs=0.05)


def test_a_small_step_is_left_out(river, monkeypatch):
    pairs = toy.pairs()
    pairs.loc[0, "middle_down"] = 0.08
    monkeypatch.setattr(tables, "pairs", lambda: pairs)
    assert len(rw.worse("Toyland")) == 0


def test_a_step_from_clean_to_still_clean_is_left_out(river, monkeypatch):
    pairs = toy.pairs()
    pairs.loc[0, ["middle_up", "middle_down"]] = 0.001, 0.008
    monkeypatch.setattr(tables, "pairs", lambda: pairs)
    assert len(rw.worse("Toyland")) == 0


def test_a_step_without_a_plant_is_left_out(river, monkeypatch):
    monkeypatch.setattr(tables, "plants", lambda: toy.plants().query("name == 'Low'").reset_index(drop=True))
    assert len(rw.worse("Toyland")) == 0


def test_another_substance(river):
    assert rw.worse("Toyland", "nitrate").station_below.tolist() == ["TOY:mouth"]
    with pytest.raises(ValueError, match="mercury"):
        rw.worse("Toyland", "mercury")


def test_worse_near_a_place(river):
    assert len(rw.worse(near=(50.1, 10.0), within=5)) == 1
    assert len(rw.worse(near=(55, 10.0), within=5)) == 0


def test_a_table_of_stations(river):
    given = pd.DataFrame({"station": ["TOY:mid", "TOY:side"], "mine": [1, 2]}, index=[7, 9])
    table = rw.add(given)
    assert table.index.tolist() == [7, 9]
    assert table.columns.tolist() == ["station", "mine", "sure", "km_to_river", "land_km2", "flow_m3s", "people", "plants", "people_served", "share", "litres_per_person", "why_sure"]
    assert table.people.tolist() == [26_000, 30_000]
    assert table.plants.tolist() == [3, 1]
    assert table.people_served.tolist() == [37_000, 15_000]
    assert table.share.iloc[0] == pytest.approx(rw.why("TOY:mid").share, abs=0.05)
    assert given.columns.tolist() == ["station", "mine"]


def test_a_table_of_places(river, monkeypatch):
    asked = []

    def on_rivers(lat, lon, river, area):
        asked.append((list(lat), list(lon), river, area))
        here = places.Place("a", 50.0, 10.0, places.Spot(**toy.spot("middle")), "high", 0.1, why="270 m from the river")
        return [here, finding.PlaceError("There's no river for the place 0, 0: sea.")]

    monkeypatch.setattr(places, "on_rivers", on_rivers)
    table = rw.add(pd.DataFrame({"Latitude": [50.0, 0.0], "Longitude": [10.0, 0.0]}))
    assert asked == [([50.0, 0.0], [10.0, 0.0], None, None)]
    assert table.sure.tolist() == ["high", "none"]
    assert table.people.tolist()[0] == 26_000
    assert table.why_sure.tolist() == ["270 m from the river", "There's no river for the place 0, 0: sea."]
    assert pd.isna(table.people[1])


@pytest.mark.parametrize("table", [pd.DataFrame({"a": [1]}), pd.DataFrame({"lat": [1]}), [1, 2]])
def test_a_table_without_places(table):
    with pytest.raises((TypeError, ValueError), match="lat"):
        rw.add(table)


def test_a_table_with_an_unknown_station(river):
    with pytest.raises(rw.PlaceError, match="TOY:nowhere"):
        rw.add(pd.DataFrame({"station": ["TOY:mid", "TOY:nowhere"]}))


def test_the_sources_are_named():
    text = rw.citation()
    assert all(word in text for word in ("riverwhy", "HydroWASTE", "GRQA", "GHSL", "HydroRIVERS", "10.5194/essd-14-559-2022", "10.5194/essd-13-5483-2021"))

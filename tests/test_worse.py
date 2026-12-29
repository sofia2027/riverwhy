"""worse(), add() and citation(). All numbers follow from toy.py."""

import pandas as pd
import pytest
import toy

import riverwhy as rw
from riverwhy import finding, places, reasons, tables


def test_where_plants_lie_in_between_and_the_water_gets_worse(river):
    table = rw.worse("Toyland")
    assert table.station_above.tolist() == ["TOY:top"]
    r = table.iloc[0]
    assert (r.station_below, r.name_below, r.country, r.km) == ("TOY:mid", "TOY - BELOW TOWN", "Toyland", 14.0)
    assert (r.substance, r.above, r.below, r.times, r.years) == ("ammonium", 0.05, 1.2, pytest.approx(24), "2016 to 2019")
    assert (r.plants, r.largest_plant, r.km_to_plant, r.people_served, r.m3_per_day) == (3, "Mid", 7.0, 30_000, 8640)
    assert r.dirtier_than > 90
    waste = 9547.2 / 86400
    assert r.share_added == pytest.approx(100 * waste / (6 + waste), abs=0.05)
    assert r.people == 25_000
    assert r.sure == "middle"  # the plants add 1.8% of the water


def test_what_the_plants_water_would_have_to_hold(river):
    """Mixing: the river's 0.05 mg/l and the plants' water make 1.2 mg/l together."""
    r = rw.worse("Toyland").iloc[0]
    waste = 9547.2 / 86400
    assert (0.05 * 6 + r.needed * waste) / (6 + waste) == pytest.approx(1.2, abs=0.01)


def test_plants_cannot_do_more_than_raw_wastewater(river, monkeypatch):
    """For 3 mg/l their water would have to hold 163 mg/l. Raw wastewater has 75 at most."""
    pairs = toy.pairs()
    pairs.loc[0, "middle_down"] = 3.0
    monkeypatch.setattr(tables, "pairs", lambda: pairs)
    assert len(rw.worse("Toyland")) == 0
    other = rw.worse("Toyland", by_plants=False)
    assert other.station_below.tolist() == ["TOY:mid"]
    assert other.needed[0] == pytest.approx(163, abs=1)
    text = str(rw.why("TOY:mid"))
    assert "To cause this, their water would have to hold 163 mg/l of ammonium." in text
    assert "Even raw wastewater holds only 20 to 75, so something else adds to it." in text


@pytest.mark.parametrize(("share", "sure"), [(0.005, "low"), (0.02, "middle"), (0.3, "high")])
def test_the_more_water_the_plants_add_the_surer(river, monkeypatch, share, sure):
    m3 = 6 * 86400 * share / (1 - share)
    monkeypatch.setattr(tables, "plants", lambda: toy.plants().assign(m3=lambda t: t.m3 * m3 / 9547.2))
    pairs = toy.pairs()
    pairs.loc[0, "middle_down"] = 0.3
    monkeypatch.setattr(tables, "pairs", lambda: pairs)
    assert rw.worse("Toyland").sure.tolist() == [sure]


@pytest.mark.parametrize(("substance", "part", "sure"), [
    ("ammonium", 0.05, "high"), ("phosphorus", 0.01, "middle"), ("ammonium", 0.009, "low"),
    ("BOD", 0.05, "middle"), ("nitrate", 0.01, "low"), ("oxygen", 0.001, "low"),
])
def test_other_substances_are_a_grade_less_sure(substance, part, sure):
    """In the test with 20,000 stretches of river, plants explained fewer of their steps."""
    assert reasons.how_sure(substance, part) == sure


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


def test_a_step_without_a_plant_is_on_the_other_list(river, monkeypatch):
    monkeypatch.setattr(tables, "plants", lambda: toy.plants().query("name == 'Low'").reset_index(drop=True))
    assert len(rw.worse("Toyland")) == 0
    r = rw.worse("Toyland", by_plants=False).iloc[0]
    assert (r.station_below, r.plants, r.largest_plant, r.people_served, r.share_added, r.people) == ("TOY:mid", 0, "", 0, 0.0, 25_000)
    assert pd.isna(r.needed)
    assert r.sure == "none"


def test_a_place_that_is_in_the_archive_twice_counts_once(river, monkeypatch):
    """Two agencies sent the samples of the same station, and some of them got lost. The longer series counts."""
    stations = pd.concat([toy.stations(), toy.stations().query("id == 'TOY:mid'").assign(id="TOY:again")], ignore_index=True)
    pairs = toy.pairs()
    pairs = pd.concat([pairs.iloc[[0]].assign(down=len(stations) - 1, samples_down=12, middle_down=1.3), pairs], ignore_index=True)
    monkeypatch.setattr(tables, "stations", lambda: stations)
    monkeypatch.setattr(tables, "pairs", lambda: pairs)
    assert rw.worse("Toyland").station_below.tolist() == ["TOY:mid"]
    assert rw.worse("Toyland").below.tolist() == [1.2]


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

    def on_rivers(lat, lon, area, river):
        asked.append((list(lat), list(lon), area, river))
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
    assert "This product riverwhy incorporates data from the HydroSHEDS version 1 database which is © World Wildlife Fund, Inc." in text  # its licence asks for it


def test_a_table_counts_the_people_on_plants_too(river, monkeypatch):
    """Nobody lives above, but the plants clean the water of 37,000 people from another valley."""
    monkeypatch.setattr(tables, "people", lambda block: toy.people() * 0)
    row = rw.add(pd.DataFrame({"station": ["TOY:mid"]})).iloc[0]
    assert (row.people, row.people_served) == (0, 37_000)
    assert row.litres_per_person == round(rw.why("TOY:mid").litres_per_person)

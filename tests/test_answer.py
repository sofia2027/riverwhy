"""why(): the facts about a place, and the words around them. All numbers follow from toy.py."""

import numpy as np
import pandas as pd
import pytest
import toy

import riverwhy as rw
from riverwhy import answer, reasons, tables


@pytest.fixture
def crowded(river, monkeypatch):
    """The same river with a hundred times as many people."""
    monkeypatch.setattr(tables, "people", lambda block: toy.people() * 100)


def test_the_facts_of_a_station(river):
    a = rw.why("TOY:mid")
    assert (a.name, a.lat, a.lon, a.sure) == ("Toy - below Town, Toyland", 50.1, 10.0, "high")
    assert (a.flow, a.land_km2, a.people, a.served, a.without_plant) == (6.0, 600.0, 26_000, 37_000, 0)
    waste = 9547.2 / 86400
    assert a.share == pytest.approx(100 * waste / (6 + waste))
    assert a.litres_per_person == pytest.approx((6 + waste) * 86.4e6 / 37_000)  # more people are on the plants than live above


def test_the_plants_above_with_their_part_of_the_river(river):
    table = rw.why("TOY:mid").plants
    assert table.name.tolist() == ["Mid 2", "Mid", "Source"]
    assert table.km_up.tolist() == [2.0, 7.0, 12.5]
    assert table.share.sum() == pytest.approx(rw.why("TOY:mid").share)
    assert table.treatment.tolist() == ["primary", "advanced", "secondary"]


def test_people_without_a_plant(river):
    assert rw.why("TOY:mouth").without_plant == 6_000  # 66,000 live there, plants for 60,000
    assert rw.why("TOY:top").without_plant == 1_000


def test_what_was_measured(river):
    water = rw.why("TOY:mid").water
    assert water.substance.tolist() == ["ammonium", "phosphorus", "oxygen"]  # the worst first
    assert water.middle.tolist() == [1.2, 0.5, 6.5]
    assert water.dirtier_than.tolist() == [97.4, 94.0, 84.0]


def test_your_own_values_get_the_same_scale(river):
    own = rw.why("TOY:top", measured={"ammonium": 100.0, "oxygen": 0.01}).water.set_index("substance")
    assert own.dirtier_than.to_dict() == {"ammonium": 100, "oxygen": 100}
    clean = rw.why("TOY:top", measured={"ammonium": 0, "oxygen": 30}).water.set_index("substance")
    assert clean.dirtier_than.to_dict() == {"ammonium": 0, "oxygen": 0}
    middle = rw.why("TOY:top", measured={"ammonium": tables.ranks().ammonium[180]}).water
    assert middle.dirtier_than.item() == pytest.approx(90, abs=1)


@pytest.mark.parametrize("measured", [{"mercury": 1}, {"ammonium": -1}, {"ammonium": "high"}, {}, 0.4])
def test_values_that_can_not_be_used(river, measured):
    with pytest.raises((TypeError, ValueError), match="ammonium"):
        rw.why("TOY:top", measured=measured)


def test_it_shows_where_the_water_gets_worse(river):
    text = str(rw.why("TOY:mid"))
    assert "Where does it get worse?" in text
    assert "14 km up, at Toy - Top Bridge, ammonium was 0.05 mg/l" in text
    assert "24 times as much" in text
    assert "In between, side rivers included: 3 plants, the largest is Mid (30,000 people, 7.0 km up). 25,000 people live there." in text
    assert "To cause this, their water would have to hold 64 mg/l of ammonium on an average day. Raw wastewater holds 20 to 75, so they can be the reason." in text


def test_water_that_does_not_get_worse(river):
    text = str(rw.why("TOY:mouth"))
    assert "Where does it get worse?" in text  # for nitrate, which is high here
    assert "nitrate was 1 mg/l" in text


def test_the_very_dirtiest(river, monkeypatch):
    values = toy.values()
    values.loc[(values.station == 1) & (values.substance == "ammonium"), "rank"] = 99.9
    monkeypatch.setattr(tables, "values", lambda: values)
    assert "one of the dirtiest of all stations" in str(rw.why("TOY:mid"))


def test_people_explain_a_dirty_crowded_river(crowded):
    a = rw.why("TOY:mid")
    assert a.reason == "people"
    assert "People and their wastewater are the likely reason." in str(a)
    assert "are among the dirtiest tenth for ammonium" in str(a)


def test_the_larger_number_of_people_counts(river, crowded):
    """Of a plant in another valley, or in a town that the map puts elsewhere, the people live elsewhere, but their water is here."""
    assert "For each person who lives above, the river has" in str(rw.why("TOY:mid"))


def test_people_on_plants_count_if_they_are_more(river):
    assert "For each person on these plants, the river has 14,000 litres" in str(rw.why("TOY:mid"))


def test_a_river_of_plant_water(river, monkeypatch):
    plants = toy.plants().assign(m3=lambda t: t.m3 * 50, served=lambda t: t.served * 50)
    monkeypatch.setattr(tables, "plants", lambda: plants)
    text = str(rw.why("TOY:mid"))
    assert "48 of every 100 litres" in text
    assert "how well the plants clean decides how clean the river is" in text


def test_most_people_without_a_plant(crowded):
    text = str(rw.why("TOY:mid"))
    assert "More than half of the people above aren't on a listed plant" in text
    assert "how well the plants clean" not in text


def test_a_plant_with_too_few_people_for_its_water(crowded, monkeypatch):
    """Some numbers of people are estimates that don't fit the water of the plant. Then riverwhy doesn't count who has no plant."""
    plants = toy.plants()
    plants.loc[plants.name == "Mid", "served"] = 100
    monkeypatch.setattr(tables, "plants", lambda: plants)
    a = rw.why("TOY:mid")
    assert any("Mid" in n and "more than 1,000 litres" in n for n in a.notes)
    assert "aren't on a listed plant" not in str(a)


def test_the_average_day_is_explained(river):
    assert "The average day has the natural flow of 1971 to 2000" in str(rw.why("TOY:mid"))
    assert "natural flow" not in str(rw.why("TOY:mid", flow=0.5))


def test_people_do_not_explain_a_dirty_empty_river(river, monkeypatch):
    plants = toy.plants().assign(m3=lambda t: t.m3 / 100, served=lambda t: t.served / 100)
    monkeypatch.setattr(tables, "plants", lambda: plants)
    monkeypatch.setattr(tables, "people", lambda block: toy.people() / 100)
    a = rw.why("TOY:mid")
    assert a.litres_per_person > 100_000
    assert a.reason == "not people"
    assert "People don't explain this." in str(a)


def test_a_clean_station_blames_nobody(crowded):
    a = rw.why("TOY:side")
    assert a.reason == "clean"
    assert "isn't dirty" in str(a)
    assert "likely reason" not in str(a)
    assert "Where does it get worse?" not in str(a)


def test_only_nitrate_is_not_a_matter_of_people(crowded):
    a = rw.why("TOY:mouth")
    assert a.water.substance[0] == "nitrate"
    assert a.reason == "nitrate"
    assert "likely reason" not in str(a).replace("People and their wastewater are the likely reason", "")


def test_a_place_where_nobody_measured(crowded, monkeypatch):
    monkeypatch.setattr(tables, "values", lambda: toy.values().query("station != 1"))
    a = rw.why("TOY:mid")
    assert a.reason == "not measured"
    assert len(a.water) == 0
    assert "How dirty is it?" in str(a)
    assert "of 100" not in str(a).split("What is above it?")[0]


def test_the_flow_of_a_day(river):
    a = rw.why("TOY:mid", flow=0.5)
    waste = 9547.2 / 86400
    assert a.share_that_day == pytest.approx(100 * waste / 0.5)
    assert "On the day with 0.5 m³/s" in str(a)
    assert a.share_on(0.5) == a.share_that_day
    days = a.share_on(pd.Series([0.5, float("nan"), 1.0]))
    assert days.round(3).fillna(-1).tolist() == [round(100 * waste / 0.5, 3), -1, round(100 * waste, 3)]


def test_a_flow_smaller_than_the_wastewater(river):
    a = rw.why("TOY:mid", flow=0.05)
    assert a.share_that_day == 100
    assert any("less than the plants" in n for n in a.notes)
    assert rw.why("TOY:mid", flow=0).share_that_day == 100
    assert rw.why("TOY:top", flow=0).share_that_day == 0


@pytest.mark.parametrize("share, words", [(0.04, "less than 0.1 of every 100 litres"), (3.0, "3 of every 100 litres"), (99.4, "99 of every 100 litres"), (99.6, "nearly 100 of every 100 litres"), (100.0, "nearly 100 of every 100 litres")])
def test_a_share_in_words(share, words):
    """100 of every 100 would mean that the river has no other water at all. Nobody knows it so exactly."""
    assert answer._of_100(share) == words


def test_less_than_a_lab_can_measure(river, monkeypatch):
    """Then the archive has the smallest amount that the lab can measure, and nobody knows how much less it is."""
    values = toy.values()
    values.loc[0, "limit"] = 1
    monkeypatch.setattr(tables, "values", lambda: values)
    text = str(rw.why("TOY:top"))
    assert "ammonium   below 0.05 mg/l   in the cleaner half of all stations" in text
    assert "nitrate    1 mg/l            dirtier than 60 of 100 stations" in text


def test_a_measured_flow_does_not_fit_a_branch(river, monkeypatch):
    branch = toy.stations().assign(**{k: v for k, v in toy.spot("branch").items()})
    monkeypatch.setattr(tables, "stations", lambda: branch)
    a = rw.why("TOY:side")
    assert any("Branch" in n and "Toy" in n for n in a.notes)
    assert a.flow is None  # the map doesn't say how the water divides
    assert np.isnan(rw.add(pd.DataFrame({"station": ["TOY:mid"]})).flow_m3s[0])
    with pytest.raises(ValueError, match="Branch"):
        a.share_on(2.0)


def test_what_flows_past_in_a_day(river):
    a = rw.why("TOY:mid")
    river_and_plants = 6.0 + 9547.2 / 86400  # m³/s, the same water as in share and litres_per_person
    assert a.per_day(3) == pytest.approx(3 * 1000 * river_and_plants * 86400)  # particles per litre to particles per day
    assert a.per_day(0.5, "mg") == pytest.approx(0.5 * river_and_plants * 86.4)  # mg per litre to kg per day
    assert a.per_day(0.5, "mg", flow=1.0) == pytest.approx(0.5 * 86.4)  # a measured flow has the plants' water in it


def test_numbers_print_as_plain_numbers(river):
    """And not as np.float64(6.0)."""
    a = rw.why("TOY:mid", flow=0.5)
    decimals = [a.lat, a.lon, a.km_to_river, a.land_km2, a.flow, a.share, a.litres_per_person, a.share_that_day, a.share_on(2), a.per_day(3)]
    assert [type(x) for x in decimals] == [float] * 10
    assert [type(x) for x in (a.people, a.served, a.without_plant)] == [int] * 3


def test_notes_say_what_to_be_careful_with(river):
    text = " ".join(rw.why("TOY:mouth").notes)
    assert "Low" in text and "sea" in text
    more = " ".join(rw.why("TOY:mid").notes)
    assert "more people than live" in more


def test_the_answer_says_what_it_did_not_look_at(river):
    for station in ("TOY:mid", "TOY:side"):
        text = str(rw.why(station))
        assert "Not looked at" in text
        assert all(word in text for word in ("fields", "industry", "mines"))


def test_the_tables_go_to_a_file(river, tmp_path):
    rw.why("TOY:mid").to_csv(tmp_path / "plants.csv")
    assert pd.read_csv(tmp_path / "plants.csv").name.tolist() == ["Mid 2", "Mid", "Source"]


def test_the_file_has_no_endless_decimals(river, tmp_path):
    place = rw.why("TOY:mid")
    place.to_csv(tmp_path / "plants.csv")
    written = pd.read_csv(tmp_path / "plants.csv", dtype=str)
    assert all(len(share.partition(".")[2]) <= 3 for share in written.share)
    assert written.share.astype(float).tolist() == pytest.approx(place.plants.share.tolist(), abs=0.0005)


def test_alike_stations_come_from_the_shipped_table():
    few, many = reasons.alike("ammonium", 500), reasons.alike("ammonium", float("inf"))
    assert few.of_100 > 25
    assert many.of_100 < 5
    assert min(few.stations, many.stations) >= 50


def test_a_plant_right_next_to_the_place(river, monkeypatch):
    """The station lies 200 m above the plant "Mid" on the map, and the plant is the largest one above it."""
    moved = toy.stations().assign(lat=[50.0, 50.02, 50.2, 50.3])
    moved.loc[1, ["km", "along"]] = [17.2, 0.28]
    monkeypatch.setattr(tables, "stations", lambda: moved)
    answer = rw.why("TOY:mid")
    assert answer.plants.name.tolist() == ["Mid", "Source"]
    assert answer.plants.km_up.tolist() == [0.0, 5.3]
    text = str(answer)
    assert "The largest is Mid: 30,000 people, right next to this place." in text
    assert "the largest is Mid (30,000 people, right next to this place)" in text or "1 plant, Mid (30,000 people, right next to this place)" in text

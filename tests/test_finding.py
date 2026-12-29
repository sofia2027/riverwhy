"""Looking up stations and plants."""

import pytest

import riverwhy as rw


def test_find_a_station_by_name_and_country():
    found = rw.stations("swartkops", country="South Africa")
    assert len(found) >= 1
    assert found.name.str.contains("swartkops", case=False).all()
    assert set(found.country) == {"South Africa"}


def test_words_can_come_in_any_order_and_without_accents():
    a, b = rw.stations("Lublin Bystrzyca"), rw.stations("bystrzyca LUBLIN")
    assert len(a) >= 1
    assert a.station.tolist() == b.station.tolist()
    assert rw.stations("Mâcon").station.tolist() == rw.stations("macon").station.tolist() != []


def test_names_have_no_broken_letters():
    """Some sources write a Š with a code that isn't a letter."""
    assert not rw.stations().name.str.contains("[\x80-\x9f]").any()
    assert "RAŠA, MOST MUTVICA" in rw.stations(country="Croatia").name.tolist()


def test_the_dirtiest_station_comes_first():
    found = rw.stations(country="Poland")
    assert found.dirtier_than.is_monotonic_decreasing
    assert found.dirtier_than.iloc[0] > 99


def test_near_a_place_the_nearest_comes_first():
    found = rw.stations(near=(51.25, 22.57), within=30)
    assert found.km_away.is_monotonic_increasing
    assert found.km_away.max() <= 30
    lublin = found[found.station == "WATERBASE:PL01S1101_3852"]
    assert lublin.km_away.item() == pytest.approx(10.0, abs=0.5)


def test_plants_near_a_place():
    found = rw.plants(near=(51.25, 22.57), within=20)
    assert "Lublin Hajdow" in found.name.str.title().tolist()
    assert found.km_away.is_monotonic_increasing


@pytest.mark.parametrize("name", ["USA", "us", "United States", "united states of america"])
def test_countries_have_several_names(name):
    assert len(rw.stations(country=name)) > 5000


def test_an_unknown_country_gets_a_hint():
    with pytest.raises(rw.PlaceError, match="Poland"):
        rw.stations(country="Polnd")


def test_nothing_found_is_an_empty_table_with_all_columns():
    found = rw.stations("no such river anywhere")
    assert len(found) == 0
    assert list(found.columns) == list(rw.stations("swartkops").columns)


def test_changing_a_result_does_not_change_the_library():
    found = rw.stations("swartkops")
    found["name"] = "changed"
    assert "changed" not in rw.stations("swartkops").name.tolist()


@pytest.mark.parametrize("near", [(151, 22), (51, 222), ("51", "x"), 51.2, (51.2,), (float("nan"), 2)])
def test_a_place_that_is_not_on_earth(near):
    with pytest.raises(rw.PlaceError, match="lat"):
        rw.stations(near=near)


def test_closed_plants_are_shown_as_closed():
    found = rw.plants(country="South Africa")
    assert "Closed" not in found[found.counts].status.tolist()
    everything = rw.plants()
    assert (~everything.counts).sum() == 1_682

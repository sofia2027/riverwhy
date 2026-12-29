"""From what someone types to a place on a river."""

from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

import riverwhy as rw
from riverwhy import places, tables

LUBLIN = "WATERBASE:PL01S1101_3852"


def test_a_station_by_its_id():
    place = places.find(LUBLIN)
    row = tables.stations().loc[place.station]
    assert row.id == LUBLIN
    assert place.name == "Bystrzyca - Sobianowice, Poland"
    assert (place.spot.first, place.spot.last, place.spot.km) == (row["first"], row["last"], row.km)
    assert place.sure == row.sure


def test_the_id_works_without_its_source():
    assert places.find("PL01S1101_3852") == places.find(LUBLIN)


def test_a_name_that_only_one_station_has():
    assert places.find("Bystrzyca Sobianowice").station == places.find(LUBLIN).station


def test_a_name_that_several_stations_have_shows_what_to_choose_from():
    with pytest.raises(rw.PlaceError, match="WATERBASE:PL01S1101_3852") as error:
        places.find("Bystrzyca")
    assert "stations" in str(error.value)


def test_a_name_that_nobody_has():
    with pytest.raises(rw.PlaceError, match=r"stations\("):
        places.find("no such river anywhere")


class Maps:
    """gaugelink with one river, and the average flow of its pieces. ``shift`` moves all its numbers, as a new map would."""

    def __init__(self, monkeypatch, shift=0, region="europe", **changes):
        self.asked, self.shift, self.regions = [], shift, SimpleNamespace(split=lambda lat, lon: {region: np.arange(len(lat))} if region else {})
        self.row = {"river_id": 20_000_007, "river_lat": 50.25, "river_lon": 10.0, "km_to_river": 0.7, "km_to_mouth": 7.5, "drains_km2": 600.0, "sure": "middle",
                    "why": "no published area", "branch_first": 20_000_001, "branch_last": 20_000_004, **changes}
        monkeypatch.setattr(places, "_gaugelink", lambda: self)
        monkeypatch.setattr(tables, "flows", lambda block: np.array([10.0, 6.0, 2.0, 1.0, 3.0, 1.5, 0.5]))
        places.on_river.cache_clear()

    def place(self, table, region):
        self.asked += table[table.station_id.str.startswith("place")].to_dict("records")
        known = tables.checks()
        known = known[known.region == region].assign(river_id=1, km_to_river=0.0, km_to_mouth=1.0, drains_km2=1.0, sure="high", why="", branch_first=lambda t: t["first"], branch_last=lambda t: t["last"])
        rows = [self.row if name.startswith("place") else known[known.lat == lat].iloc[0].to_dict() for name, lat in zip(table.station_id, table.latitude)]
        return pd.DataFrame(rows).assign(branch_first=lambda t: t.branch_first + self.shift)


def test_any_point_goes_to_its_river(monkeypatch):
    maps = Maps(monkeypatch)
    place = places.find((50.25, 10.01), river="Toy", area_km2=600)
    assert place.spot == rw.above.Spot(20_000_001, 20_000_004, 7.5, 0.5, 6.0, 600.0)
    assert place.station is None
    assert (place.lat, place.lon, place.km_to_river, place.sure) == (50.25, 10.01, 0.7, "middle")
    assert place.name == "50.25, 10.01"
    asked = maps.asked[0]
    assert (asked["latitude"], asked["longitude"], asked["river"], asked["drainage_area_km2"]) == (50.25, 10.01, "Toy", 600)


def test_the_same_point_is_only_looked_up_once(monkeypatch):
    maps = Maps(monkeypatch)
    places.find((50.25, 10.01))
    places.find((50.25, 10.01))
    assert len(maps.asked) == 1


def test_a_point_without_a_river_says_why(monkeypatch):
    nothing = dict.fromkeys(["river_id", "river_lat", "river_lon", "km_to_river", "km_to_mouth", "branch_first", "branch_last"], pd.NA)
    Maps(monkeypatch, sure="none", why="no river within 5 km", **nothing)
    with pytest.raises(rw.PlaceError, match="no river within 5 km"):
        places.find((50.25, 10.01))


def test_a_point_on_a_bit_that_the_map_is_missing(monkeypatch):
    """gaugelink adds the start of a branch. That bit has no land and no water of its own on the map."""
    Maps(monkeypatch, branch_first=20_000_006, branch_last=20_000_006)
    spot = places.find((50.25, 10.01)).spot
    assert (spot.first, spot.last, spot.flow) == (20_000_006, 20_000_006, 0.0)


def test_river_and_area_belong_to_a_point():
    with pytest.raises(ValueError, match="river"):
        places.find(LUBLIN, river="Bystrzyca")


@pytest.mark.parametrize("area", [0, -5, "many", float("nan")])
def test_an_area_has_to_be_a_number(area):
    with pytest.raises(ValueError, match="area_km2"):
        places.find((50.25, 10.01), area_km2=area)


@pytest.mark.parametrize("name", ["BYSTRZYCA - SOBIANOWICE", "Bystrzyca - Sobianowice"])
def test_capitals_are_made_readable(name):
    assert places.readable(name) == "Bystrzyca - Sobianowice"


@pytest.mark.parametrize(("name", "shown"), [("Rhône à Arles", "Rhône à Arles"), ("S2H005Q01 Lubisi Dam", "S2H005Q01 Lubisi Dam"), ("LUBLIN UL ROSLINNA", "Lublin ul Roslinna"), ("AT UITENHAGE/NIVENS BRIDGE", "At Uitenhage/Nivens Bridge"), ("ŁÓDŹ-LUBLINEK", "Łódź-Lublinek"), ("KING'S LYNN", "King's Lynn"), ("DWJ 30 JUKSKEI", "DWJ 30 Jukskei"), ("", "Name not available")])
def test_other_names_stay(name, shown):
    assert places.readable(name) == shown


def test_a_much_larger_river_nearby_is_named(monkeypatch):
    """A point next to a large river can end up on a small side stream."""
    Maps(monkeypatch, why="no published area; 272 m from the river; a river 281 times larger is 1.3 km away; it drains only 33 km2 on the map")
    a = rw.why((50.25, 10.01))
    assert a.larger_river == "a river 281 times larger is 1.3 km away"
    title = str(a).split("How dirty")[0]
    assert "A river 281 times larger is 1.3 km away" in title
    assert "river=" in title
    assert "area_km2=" in title


def test_no_larger_river_no_words_about_it(monkeypatch):
    Maps(monkeypatch)
    a = rw.why((50.25, 10.01))
    assert a.larger_river == ""
    assert "larger" not in str(a).split("How dirty")[0]
    assert "0.7 km" in str(a).split("How dirty")[0] or "700 m" in str(a).split("How dirty")[0]


def test_gaugelink_still_says_it_in_these_words():
    rivers = pytest.importorskip("gaugelink.rivers")
    gauge = SimpleNamespace(piece=1, km=0.27, km_to_end=80.0, larger_km=1.3, larger_by=281.0, drains=33.0, asked=0, agree=0, by_name=False)
    assert places.larger_river(rivers._judge_by_position(gauge)[1]) == "a river 281 times larger is 1.3 km away"


def test_a_map_with_other_numbers_is_noticed(monkeypatch):
    """The tables point to river pieces by gaugelink's numbers. With other numbers every answer would be wrong."""
    Maps(monkeypatch, shift=3)
    with pytest.raises(RuntimeError, match="newest riverwhy"):
        places.find((50.25, 10.01))


def test_a_place_on_no_map(monkeypatch):
    Maps(monkeypatch, region=None)
    with pytest.raises(rw.PlaceError, match="not on any of the river maps"):
        places.find((0.0, 0.0))


def test_every_map_has_points_to_check():
    known = tables.checks()
    assert set(known.region) == set(tables.REGIONS)
    assert (known.groupby("region").size() == 3).all()
    for region, rows in known.groupby("region"):
        block = (tables.REGIONS.index(region) + 1) * tables.BLOCK
        assert rows["first"].between(block, block + tables.BLOCK - 1).all()

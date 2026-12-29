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


NOTHING = dict.fromkeys(["river_id", "river_lat", "river_lon", "km_to_river", "km_to_mouth", "branch_first", "branch_last"], pd.NA) | {"sure": "none"}


class Maps:
    """gaugelink with a few rivers. ``shift`` moves all its numbers, as a new map would.

    The place itself lies on ``row``. riverwhy also asks for a river of each size around it: ``others`` has the
    km² from which on a river answers, and what it says.
    """

    def __init__(self, monkeypatch, shift=0, region="europe", others=None, **changes):
        self.asked, self.sizes, self.shift, self.others, self.regions = [], [], shift, others or {}, SimpleNamespace(split=lambda lat, lon: {region: np.arange(len(lat))} if region else {})
        self.row = self.river(20_000_001, 20_000_004, km=0.7) | {"km_to_mouth": 7.5, "drains_km2": 600.0, "sure": "middle", "why": "no published area", **changes}
        monkeypatch.setattr(places, "_gaugelink", lambda: self)
        monkeypatch.setattr(tables, "flows", lambda block: np.array([10.0, 6.0, 2.0, 1.0, 3.0, 1.5, 0.5]))
        places.on_river.cache_clear()

    @staticmethod
    def river(first, last, km, lat=50.25, lon=10.0, **more):
        return {"river_id": first, "river_lat": lat, "river_lon": lon, "km_to_river": km, "km_to_mouth": 1.0, "drains_km2": 1.0, "sure": "low", "why": "", "branch_first": first, "branch_last": last, **more}

    def place(self, table, region):
        assert table.station_id.is_unique
        known, rows = tables.checks(), []
        for r in table.to_dict("records"):
            if r["station_id"].startswith("place"):
                self.asked.append(r)
                rows.append(self.row)
            elif r["station_id"].startswith("size"):
                self.sizes.append(r["drainage_area_km2"])
                found = [river for least, river in sorted(self.others.items()) if least <= r["drainage_area_km2"]]
                rows.append(found[-1] if found else NOTHING | {"why": "no river here", "drains_km2": 1.0})
            else:
                c = known[(known.region == region) & (known.lat == r["latitude"])].iloc[0]
                rows.append(self.river(c["first"], c["last"], 0.0))
        return pd.DataFrame(rows).assign(branch_first=lambda t: t.branch_first + self.shift)


def test_any_point_goes_to_its_river(monkeypatch):
    maps = Maps(monkeypatch)
    place = places.find((50.25, 10.01), area_km2=600)
    assert place.spot == rw.above.Spot(20_000_001, 20_000_004, 7.5, 0.5, 6.0, 600.0)
    assert place.station is None
    assert (place.lat, place.lon, place.km_to_river, place.sure) == (50.25, 10.01, 0.7, "middle")
    assert place.name == "50.25, 10.01"
    asked = maps.asked[0]
    assert (asked["latitude"], asked["longitude"], asked["drainage_area_km2"]) == (50.25, 10.01, 600)


def test_the_same_point_is_only_looked_up_once(monkeypatch):
    maps = Maps(monkeypatch)
    places.find((50.25, 10.01))
    places.find((50.25, 10.01))
    assert len(maps.asked) == 1


def test_a_point_without_a_river_says_where_the_nearest_one_is(monkeypatch):
    small, large = Maps.river(20_000_005, 20_000_006, km=1.6, lat=50.264, lon=10.013), Maps.river(20_000_000, 20_000_007, km=2.4, lat=50.2712, lon=10.02)
    Maps(monkeypatch, others={8: small, 1000: large}, **NOTHING, why="no published area, and no river within 1 km")
    with pytest.raises(rw.PlaceError) as error:
        places.find((50.25, 10.01))
    assert str(error.value) == ("There's no river within 1 km of 50.25, 10.01 on the map. The nearest one is 1.6 km away, at (50.264, 10.013). "
                                "One with 6.7 times as much water is 2.4 km away, at (50.2712, 10.02).")


def test_a_point_far_from_every_river(monkeypatch):
    Maps(monkeypatch, **NOTHING, why="no river within 5 km")
    with pytest.raises(rw.PlaceError, match="no river within 5 km of 50.25, 10.01 on the map. Please check that the first number is the latitude"):
        places.find((50.25, 10.01))


def test_an_area_that_fits_no_river(monkeypatch):
    Maps(monkeypatch, others={8: Maps.river(20_000_005, 20_000_006, km=0.4, lat=50.264, lon=10.013)}, **NOTHING, why="no river here drains the published 600 km²")
    with pytest.raises(rw.PlaceError) as error:
        places.find((50.25, 10.01), area_km2=600)
    assert str(error.value) == "No river within 5 km of 50.25, 10.01 has about 600 km² of land on the map. The nearest one is 400 m away, at (50.264, 10.013)."


def test_a_point_on_a_bit_that_the_map_is_missing(monkeypatch):
    """gaugelink adds the start of a branch. That bit has no land and no water of its own on the map."""
    Maps(monkeypatch, branch_first=20_000_006, branch_last=20_000_006)
    spot = places.find((50.25, 10.01)).spot
    assert (spot.first, spot.last, spot.flow) == (20_000_006, 20_000_006, 0.0)


def test_an_area_belongs_to_a_point():
    with pytest.raises(ValueError, match="area_km2"):
        places.find(LUBLIN, area_km2=600)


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


STREAM = {"branch_first": 20_000_005, "branch_last": 20_000_006}  # 1.5 m³/s on average


def test_a_larger_river_nearby_is_shown(monkeypatch):
    """A point next to a large river can end up on a small side stream."""
    Maps(monkeypatch, others={8: Maps.river(20_000_005, 20_000_006, km=0.7), 1000: Maps.river(20_000_000, 20_000_007, km=1.3, lat=50.26124, lon=10.02)}, **STREAM)
    a = rw.why((50.25, 10.01))
    assert a.larger_river == (50.2612, 10.02)
    title = str(a).split("How dirty")[0]
    assert "A river with 6.7 times as much water is 1.3 km away. If you mean that one: riverwhy.why((50.2612, 10.02))" in title


@pytest.mark.parametrize("other", [
    Maps.river(20_000_000, 20_000_007, km=2.4),  # too far away to be mixed up
    Maps.river(20_000_004, 20_000_006, km=0.9),  # only twice the water: the same river a bit further down
    Maps.river(20_000_005, 20_000_006, km=0.7),  # the river itself
])
def test_no_larger_river_no_words_about_it(monkeypatch, other):
    Maps(monkeypatch, others={8: other}, **STREAM)
    a = rw.why((50.25, 10.01))
    assert a.larger_river is None
    assert "If you mean" not in str(a)
    assert "700 m" in str(a).split("How dirty")[0]


def test_who_gives_the_area_means_that_river(monkeypatch):
    Maps(monkeypatch, others={1000: Maps.river(20_000_000, 20_000_007, km=1.3)}, **STREAM)
    assert rw.why((50.25, 10.01), area_km2=40).larger_river is None


def test_a_river_of_every_size_is_looked_for(monkeypatch):
    """From the smallest streams of the map up to the Amazon with 5.9 million km², each at most half as large again as asked."""
    maps = Maps(monkeypatch)
    places.find((50.25, 10.01))
    sizes = np.array(maps.sizes)
    assert sizes.min() <= 10 and sizes.max() * 1.5 > 5_900_000
    assert (sizes[1:] / sizes[:-1]).max() <= 2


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

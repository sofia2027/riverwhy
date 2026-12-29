"""What lies above a place: plants, people and water. All numbers can be checked by hand in toy.py."""

import pytest
import toy

from riverwhy import above
from riverwhy.above import Spot


def names(piece, along=1.0):
    found = above.plants(Spot(**toy.spot(piece, along)))
    return found.name.tolist()


def test_all_plants_of_the_river_are_above_its_mouth_nearest_first(river):
    assert names("mouth") == ["Low", "Mid 2", "Mid", "Side", "Source"]


def test_a_side_stream_has_only_its_own_plants(river):
    assert names("lower side") == ["Side"]
    assert names("brook") == []


def test_on_the_same_piece_only_what_lies_further_up_counts(river):
    assert names("middle", 0.5) == ["Mid", "Source"]
    assert names("middle", 0.1) == ["Source"]
    assert names("mouth", 0.2) == ["Mid 2", "Mid", "Side", "Source"]


def test_the_distance_is_measured_along_the_river(river):
    found = above.plants(Spot(**toy.spot("mouth"))).set_index("name").km_up
    assert found.to_dict() == pytest.approx({"Low": 5.0, "Mid 2": 12.0, "Mid": 17.0, "Side": 18.0, "Source": 22.5})


def test_people_above(river):
    assert above.people(Spot(**toy.spot("mouth"))) == 1000 + 2000 + 500 + 100 + 3000
    assert above.people(Spot(**toy.spot("brook"))) == 100


def test_of_the_people_on_its_own_piece_only_those_further_up_count(river):
    assert above.people(Spot(**toy.spot("middle", 0.25))) == 0.25 * 2000 + 500 + 100


def test_a_branch_gets_what_lies_above_the_split(river):
    """The branch leaves the middle 4 km above its lower end, so "Mid" is above it and "Mid 2" is not."""
    assert names("branch") == ["Mid", "Source"]
    found = above.plants(Spot(**toy.spot("branch"))).set_index("name").km_up
    assert found.to_dict() == pytest.approx({"Mid": 12.0 + 3.0, "Source": 12.0 + 8.5})
    assert above.people(Spot(**toy.spot("branch"))) == pytest.approx(400 + 0.6 * 2000 + 500 + 100)


def test_the_water_of_a_branch_comes_with_the_river_above_the_split(river):
    assert above.flow(Spot(**toy.spot("branch"))) == pytest.approx(0.5 + 6.0)
    assert above.flow(Spot(**toy.spot("middle"))) == pytest.approx(6.0)


def test_a_place_above_the_split_gets_nothing_from_the_branch(river):
    assert names("middle", 0.5) == ["Mid", "Source"]
    assert above.people(Spot(**toy.spot("source"))) == 500


def test_below_a_split_whose_branch_comes_back_nothing_counts_twice(river, monkeypatch):
    """The branch leaves the middle and comes back as the side stream."""
    back = toy.splits().assign(starts=toy.BLOCK + 5, starts_km=23.0)
    monkeypatch.setattr(above.tables, "splits", lambda: back)
    assert names("mouth") == ["Low", "Mid 2", "Mid", "Side", "Source"]
    assert above.people(Spot(**toy.spot("mouth"))) == 6600
    assert above.flow(Spot(**toy.spot("mouth"))) == pytest.approx(10.0)
    assert names("lower side") == ["Side", "Mid", "Source"]

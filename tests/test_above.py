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
    assert above.people(Spot(**toy.spot("mouth"))) == 10_000 + 20_000 + 5_000 + 1_000 + 30_000
    assert above.people(Spot(**toy.spot("brook"))) == 1_000


def test_of_the_people_on_its_own_piece_only_those_further_up_count(river):
    assert above.people(Spot(**toy.spot("middle", 0.25))) == 0.25 * 20_000 + 5_000 + 1_000


def test_a_branch_gets_what_lies_above_the_split(river):
    """The branch leaves the middle 4 km above its lower end, so "Mid" is above it and "Mid 2" is not."""
    assert names("branch") == ["Mid", "Source"]
    found = above.plants(Spot(**toy.spot("branch"))).set_index("name").km_up
    assert found.to_dict() == pytest.approx({"Mid": 12.0 + 3.0, "Source": 12.0 + 8.5})
    assert above.people(Spot(**toy.spot("branch"))) == pytest.approx(4_000 + 0.6 * 20_000 + 5_000 + 1_000)


def test_the_water_of_a_branch_comes_with_the_river_above_the_split(river):
    assert above.flow(Spot(**toy.spot("branch"))) == pytest.approx(0.5 + 6.0)
    assert above.flow(Spot(**toy.spot("middle"))) == pytest.approx(6.0)


def test_a_place_above_the_split_gets_nothing_from_the_branch(river):
    assert names("middle", 0.5) == ["Mid", "Source"]
    assert above.people(Spot(**toy.spot("source"))) == 5_000


def test_below_a_split_whose_branch_comes_back_nothing_counts_twice(river, monkeypatch):
    """The branch leaves the middle and comes back as the side stream."""
    back = toy.splits().assign(starts=toy.BLOCK + 5, starts_km=23.0)
    monkeypatch.setattr(above.tables, "splits", lambda: back)
    assert names("mouth") == ["Low", "Mid 2", "Mid", "Side", "Source"]
    assert above.people(Spot(**toy.spot("mouth"))) == 66_000
    assert above.flow(Spot(**toy.spot("mouth"))) == pytest.approx(10.0)
    assert names("lower side") == ["Side", "Mid", "Source"]


@pytest.mark.parametrize("piece", toy.PIECES)
def test_the_sums_are_those_of_the_table(river, piece):
    spot = Spot(**toy.spot(piece, 0.6))
    found, sums = above.plants(spot), above.sums(spot)
    assert sums.plants == len(found)
    assert sums.served == found.served.sum()
    assert sums.m3 == pytest.approx(found.m3.sum())
    assert sums.people == above.people(spot)
    assert sums.flow == above.flow(spot)


def test_share_and_litres_of_a_place(river):
    """Below the middle: 9547.2 m³ a day from three plants, 6 m³/s of river, plants for 37,000 people."""
    sums = above.sums(Spot(**toy.spot("middle")))
    waste = (8640 + 864 + 43.2) / 86400
    assert sums.share == pytest.approx(waste / (6 + waste))
    assert sums.litres_per_person == pytest.approx((6 + waste) * 86400 * 1000 / 37_000)


def test_nobody_and_nothing_above(river, monkeypatch):
    monkeypatch.setattr(above.tables, "people", lambda block: toy.people() * 0)
    sums = above.sums(Spot(**toy.spot("brook")))
    assert (sums.plants, sums.people, sums.share) == (0, 0, 0)
    assert sums.litres_per_person == float("inf")


def test_a_dry_river_is_all_wastewater(river):
    """The map gives 0 m³/s for some streams in dry land."""
    dry = Spot(**{**toy.spot("side"), "flow": 0.0})
    assert above.sums(dry).share == 1
    nothing = Spot(**{**toy.spot("brook"), "flow": 0.0})
    assert above.sums(nothing).share == 0


def test_a_branch_has_a_name(river):
    assert above.branch(Spot(**toy.spot("branch"))) == ("Branch", "Toy")
    assert above.branch(Spot(**toy.spot("mouth"))) is None


# The map shows where a plant stands, and not where its pipe ends. So a plant that the map puts right below a place counts.
# "Mid" comes to the river at km 17.0 and stands at 50.01, 10.0.

def right_above_mid(km, piece="middle", **changes):
    first, last, below, length, flow, _ = toy.PIECES[piece]
    return Spot(**{**toy.spot(piece, 1 - (km - below) / length), "lat": 50.02, "lon": 10.0, **changes})


@pytest.mark.parametrize("km, found", [(17.2, ["Mid", "Source"]), (17.3, ["Source"])])
def test_a_plant_at_most_250_m_below_a_place_counts_as_above_it(river, km, found):
    spot = right_above_mid(km)
    assert above.plants(spot).name.tolist() == found
    assert above.sums(spot).plants == len(found)
    assert above.plants(spot).km_up.iloc[0] == (0 if "Mid" in found else pytest.approx(22.5 - km))


def test_a_plant_far_away_with_the_same_way_to_the_sea_does_not_count(river):
    assert above.plants(right_above_mid(17.2, lat=50.04)).name.tolist() == ["Source"]  # it stands 3.3 km from the place


def test_a_stream_does_not_get_the_plant_of_the_large_river_next_to_it(river, monkeypatch):
    """The brook joins the middle at km 20. A plant right below on the middle doesn't put its water into the brook."""
    moved = toy.plants()
    moved.loc[moved.name == "Mid", "km"] = 19.95
    monkeypatch.setattr(above.tables, "plants", lambda: moved)
    assert above.plants(right_above_mid(20.0, "brook")).empty
    assert above.plants(right_above_mid(20.0, "source")).name.tolist() == ["Source"]
    assert above.plants(right_above_mid(20.0, "brook", flow=3.0)).name.tolist() == ["Mid"]


def test_between_two_places_it_counts_at_both_ends(river):
    upper, lower = right_above_mid(17.2), Spot(**toy.spot("middle"))
    assert above.between(lower, upper).name.tolist() == ["Mid 2", "Mid"]
    top = Spot(**toy.spot("source"))
    assert above.between(right_above_mid(17.2), top).name.tolist() == ["Mid"]

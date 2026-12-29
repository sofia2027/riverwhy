"""The judgement, and the walk up the river. All numbers follow from toy.py."""

import pandas as pd
import pytest
import toy

import riverwhy as rw
from riverwhy import places, reasons, tables


def water(**ranks) -> pd.DataFrame:
    return pd.DataFrame({"substance": list(ranks), "middle": 1.0, "dirtier_than": list(ranks.values())}).sort_values("dirtier_than", ascending=False, ignore_index=True)


@pytest.mark.parametrize(("ranks", "litres", "reason"), [
    ({"ammonium": 97}, 500, "people"),
    ({"phosphorus": 95}, 2_000, "people"),
    ({"ammonium": 97}, 5_000, "partly people"),
    ({"ammonium": 97}, 50_000, "not people"),
    ({"ammonium": 97}, float("inf"), "not people"),
    ({"nitrate": 99, "ammonium": 93}, 500, "people"),  # ammonium says more about people than nitrate
    ({"nitrate": 99, "ammonium": 89}, 500, "nitrate"),
    ({"ammonium": 89, "nitrate": 20}, 500, "clean"),
    ({}, 500, "not measured"),
])
def test_the_judgement(ranks, litres, reason):
    assert reasons.judge(water(**ranks), litres)[0] == reason


def test_the_judgement_comes_with_stations_alike():
    _, alike = reasons.judge(water(phosphorus=95, ammonium=91), 500)
    assert alike.substance == "phosphorus"
    assert alike.of_100 == round(100 * alike.dirty / alike.stations) > 40


def test_the_step_right_above(river):
    step = reasons.step(places.find("TOY:mid"), rw.why("TOY:mid").water)
    assert (step.worse, step.passed, step.station, step.km, step.below_km) == (True, 0, "TOY:top", 14.0, 0.0)
    assert (step.there, step.here, step.times, step.years) == (0.05, 1.2, pytest.approx(24), "2016 to 2019")
    assert sorted(step.plants.name) == ["Mid", "Mid 2", "Source"]


@pytest.fixture
def dirty_mouth(river, monkeypatch):
    """The mouth is as dirty as the station above it, so the reason lies further up."""
    values, pairs = toy.values(), toy.pairs()
    values.loc[(values.station == 2) & (values.substance == "ammonium"), ["middle", "rank"]] = 1.3, 98.0
    pairs.loc[(pairs.down == 2) & (pairs.up == 1), ["middle_up", "middle_down"]] = 1.2, 1.3
    monkeypatch.setattr(tables, "values", lambda: values)
    monkeypatch.setattr(tables, "pairs", lambda: pairs)
    return pairs


def test_the_step_further_up(dirty_mouth):
    step = reasons.step(places.find("TOY:mouth"), rw.why("TOY:mouth").water)
    assert (step.worse, step.passed, step.station, step.km) == (True, 1, "TOY:top", 24.0)
    assert (step.below, step.below_id, step.below_km) == ("Toy - below Town", "TOY:mid", 10.0)
    text = str(rw.why("TOY:mouth"))
    assert "Between Toy - Top Bridge (24 km up) and Toy - below Town (10 km up), ammonium rose from 0.05 to 1.2 mg/l" in text
    assert 'riverwhy.why("TOY:mid")' in text


def test_no_step_at_all(dirty_mouth):
    dirty_mouth.loc[dirty_mouth.down == 1, "middle_up"] = 1.1
    dirty_mouth.loc[dirty_mouth.substance == "nitrate", "down"] = -1
    step = reasons.step(places.find("TOY:mouth"), rw.why("TOY:mouth").water)
    assert (step.worse, step.passed, step.km) == (False, 2, 24.0)
    assert "At both stations up the river, as far as Toy - Top Bridge (24 km up), ammonium is about as high." in str(rw.why("TOY:mouth"))


def test_only_one_station_above(dirty_mouth):
    dirty_mouth.loc[dirty_mouth.up == 0, "down"] = -1
    assert "At the next station up the river, Toy - below Town (10 km up), ammonium is about as high." in str(rw.why("TOY:mouth"))


def test_a_common_difference_is_no_proof(dirty_mouth):
    """Twice as much ammonium is less than the 2.25 times that one in ten steps has without any plant."""
    dirty_mouth.loc[dirty_mouth.up == 0, "down"] = -1
    dirty_mouth.loc[dirty_mouth.up == 1, "middle_up"] = 0.65
    text = str(rw.why("TOY:mouth"))
    assert "At the next station up the river, Toy - below Town (10 km up), ammonium was 0.65 mg/l in the same years" in text
    assert "Here it was 1.3, 2 times as much." in text
    assert "Such a difference is common between two stations" in text
    assert "about as high" not in text


def test_it_rises_little_by_little(dirty_mouth):
    dirty_mouth.loc[dirty_mouth.substance == "nitrate", "down"] = -1
    dirty_mouth.loc[dirty_mouth.up == 1, "middle_up"] = 0.65
    dirty_mouth.loc[dirty_mouth.down == 1, "middle_up"] = 0.6
    text = str(rw.why("TOY:mouth"))
    assert "From Toy - Top Bridge (24 km up) to here, ammonium rises to 4 times as much. It does so little by little over 2 stations, and no step stands out." in text


def test_it_is_even_higher_further_up(dirty_mouth):
    dirty_mouth.loc[dirty_mouth.substance == "nitrate", "down"] = -1
    dirty_mouth.loc[dirty_mouth.down == 1, "middle_up"] = 5.0
    assert "At Toy - Top Bridge (24 km up) ammonium is even higher. So the reason lies further up." in str(rw.why("TOY:mouth"))


def on(piece: str, along: float, name: str, **more) -> pd.DataFrame:
    """One more station for the made-up river."""
    return toy.stations().tail(1).assign(id=f"TOY:{name}", site=50, name=name, **{"river": "", **toy.spot(piece, along), **more})


def with_stations(monkeypatch, *more) -> None:
    table = pd.concat([toy.stations(), *more], ignore_index=True)
    monkeypatch.setattr(tables, "stations", lambda: table)


def test_a_side_stream_is_not_the_same_river(river, monkeypatch):
    large = on("lower side", 0.5, "large side", flow=9.0, stem=toy.BLOCK + 4)
    with_stations(monkeypatch, large)
    assert "TOY:large side" not in rw.why("TOY:mouth").stations.station.tolist()
    assert "TOY:mouth" not in rw.why("TOY:large side").stations.station.tolist()


def test_a_station_named_after_another_river_is_left_out(river, monkeypatch):
    """Small streams aren't on the map, so their stations can end up on the river next to them."""
    wrong, foreign = on("middle", 0.5, "wrong", river="potok jeuk", stem=toy.BLOCK), on("middle", 0.4, "foreign", river="jouet", stem=toy.BLOCK, country="Elsewhere")
    unknown = on("middle", 0.3, "unknown", stem=toy.BLOCK)
    with_stations(monkeypatch, wrong, foreign, unknown)
    assert rw.why("TOY:mid").stations.query("side == 'above'").station.tolist() == ["TOY:foreign", "TOY:unknown", "TOY:top"]


def test_less_oxygen_is_worse(river, monkeypatch):
    values = toy.values()
    values.loc[values.substance == "oxygen", "rank"] = 99.0
    row = {"up": 0, "down": 1, "km": 14.0, "same_years": 1, "substance": "oxygen", "from": 2016, "to": 2016, "samples_up": 20, "samples_down": 22, "middle_up": 10.0, "middle_down": 6.5}
    monkeypatch.setattr(tables, "values", lambda: values)
    monkeypatch.setattr(tables, "pairs", lambda: pd.DataFrame([row]))
    step = reasons.step(places.find("TOY:mid"), rw.why("TOY:mid").water)
    assert (step.worse, step.years) == (True, "2016")
    text = str(rw.why("TOY:mid"))
    assert "oxygen was 10 mg/l" in text
    assert "35% less" in text


def test_your_own_value_is_compared_with_the_next_station_above(river):
    place = places.Place("your place", 50.0, 10.0, places.Spot(**toy.spot("middle", 0.9)), "high", 0.1)
    own = pd.DataFrame({"substance": ["ammonium"], "middle": [2.0], "dirtier_than": [99.0]})
    step = reasons.step(place, own)
    assert (step.worse, step.station, step.km, step.same_years, step.years) == (True, "TOY:top", 13.0, False, "2015 to 2020")
    assert step.times == pytest.approx(40)


def test_the_stations_on_the_same_river(river):
    table = rw.why("TOY:mid").stations
    assert table.station.tolist() == ["TOY:top", "TOY:mouth"]
    assert table.side.tolist() == ["above", "below"]
    assert table.km.tolist() == [14.0, 10.0]
    assert table.ammonium.tolist() == [0.05, 0.06]


def test_only_stations_of_the_same_size_belong_to_the_river(river):
    assert rw.why("TOY:mouth").stations.station.tolist() == ["TOY:mid"]  # the side stream and the source are too small


def test_a_branch_and_its_river_know_each_other(river, monkeypatch):
    with_stations(monkeypatch, on("branch", 0.5, "branch", stem=toy.BLOCK + 6), on("middle", 0.2, "upper", stem=toy.BLOCK))
    found = rw.why("TOY:branch").stations
    assert found[["station", "side", "km"]].values.tolist() == [["TOY:upper", "above", 8.0 + 4.0]]  # 8 km up to the start of the branch, then 4 km up the river
    found = rw.why("TOY:upper").stations.query("side == 'below'")
    assert found[["station", "km"]].values.tolist() == [["TOY:mid", 8.0], ["TOY:branch", 12.0], ["TOY:mouth", 18.0]]


def test_it_looks_at_every_substance_that_is_high(river, monkeypatch):
    values = toy.values()
    values.loc[(values.station == 1) & (values.substance == "phosphorus"), "rank"] = 99.0  # the worst, but no station above has it
    monkeypatch.setattr(tables, "values", lambda: values)
    step = reasons.step(places.find("TOY:mid"), rw.why("TOY:mid").water)
    assert (step.substance, step.worse, step.station) == ("ammonium", True, "TOY:top")


def test_a_jump_counts_more_than_none(dirty_mouth, monkeypatch):
    """Ammonium is the worst and has no jump. Nitrate is high as well, and has one."""
    dirty_mouth.loc[dirty_mouth.down == 1, "middle_up"] = 1.1
    step = reasons.step(places.find("TOY:mouth"), rw.why("TOY:mouth").water)
    assert (step.substance, step.worse) == ("nitrate", True)


def test_other_years_need_a_larger_step(river, monkeypatch):
    """Ammonium differs more between years, so three times as much is no clear step then."""
    pairs = toy.pairs()
    monkeypatch.setattr(tables, "pairs", lambda: pairs)
    pairs.loc[0, "middle_up"] = 0.4
    assert reasons.step(places.find("TOY:mid"), rw.why("TOY:mid").water).worse
    pairs.loc[0, "same_years"] = 0
    assert not reasons.step(places.find("TOY:mid"), rw.why("TOY:mid").water).worse
    pairs.loc[0, "middle_up"] = 0.2
    step = reasons.step(places.find("TOY:mid"), rw.why("TOY:mid").water)
    assert (step.worse, step.same_years) == (True, False)
    assert "ammonium was 0.2 mg/l in 2016 to 2019. Here it was 1.2" in str(rw.why("TOY:mid"))

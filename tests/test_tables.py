"""The real tables that travel with the library."""

import numpy as np
import pytest

from riverwhy import tables


def test_plants_come_in_the_order_of_the_river_numbers():
    t = tables.plants()
    assert t["first"].is_monotonic_increasing
    assert t["first"].min() >= tables.BLOCK
    assert t.id.is_unique
    assert len(t) > 55_000


def test_closed_and_planned_plants_do_not_count():
    everything = tables.all_plants()
    assert len(everything) == 58_502
    assert set(tables.plants().status.dropna()) == {"Operational", "Construction Completed"}
    assert len(everything) - everything.runs.sum() == 1_682


def test_names_are_names():
    """Two sources write a placeholder where a name is missing, and in China the list only has the province."""
    names = tables.stations().name.str.casefold()
    assert not names.isin(["see nametext", "no international name", "nan", "none"]).any()
    china = tables.all_plants().query("country == 'China'").name
    assert china.str.startswith("a plant in ").all()


def test_every_measured_value_belongs_to_a_station():
    stations, values = tables.stations(), tables.values()
    assert values.station.isin(stations.index).all()
    assert set(values.substance) == set(tables.SUBSTANCES)
    assert (values.samples >= 6).all()
    assert (values["from"] >= 2000).all()
    assert values["rank"].between(0, 100).all()


def test_the_limit_of_a_lab_is_no_dirt():
    """"Below 0.2 mg/l" can be clean or quite dirty. Such a value is only kept if it's low, so that the place is clean anyway."""
    v = tables.values()
    assert v.limit.isin([0, 1]).all() and v.limit.sum() > 1000
    assert v[v.limit == 1]["rank"].max() < 50


def test_pairs_go_down_the_river():
    pairs, stations = tables.pairs(), tables.stations()
    up, down = stations.loc[pairs.up], stations.loc[pairs.down]
    assert (pairs.km > 0).all()
    assert (up["first"].to_numpy() // tables.BLOCK == down["first"].to_numpy() // tables.BLOCK).all()


# The map's own regions, with the people the United Nations count there in 2025. Asia goes from Turkey to Japan, and the
# islands from Sumatra to New Zealand are "australasia": Indonesia 285, the Philippines 117 and Australia 27 million.
@pytest.mark.parametrize(("number", "billions"), [(1, 1.54), (2, 1.13), (4, 4.0), (5, 0.45), (6, 0.44), (7, 0.61)])
def test_the_people_of_a_region(number, billions):
    living = tables.people(number * tables.BLOCK)
    assert living.sum() / 1e9 == pytest.approx(billions, rel=0.05)
    assert np.isfinite(living).all()
    assert (living >= 0).all()


def test_nearly_everyone_lives_on_a_river():
    together = sum(tables.people(number * tables.BLOCK).sum() for number in range(1, 10))
    assert together / 1e9 == pytest.approx(8.19, rel=0.01)


def test_splits_have_everything_a_branch_needs():
    splits = tables.splits()
    assert len(splits) == 109
    assert splits.notna().all(axis=None)
    assert splits.along.between(0, 1).all()
    assert splits[splits.branch == "Waal"].flow.item() == pytest.approx(2354, abs=1)


@pytest.mark.parametrize("number", [1, 2, 7])
def test_the_flow_of_a_piece_is_that_of_the_map(number):
    """The table of stations has the exact flow of their river pieces."""
    s = tables.stations()
    s = s[(s["first"] // tables.BLOCK == number) & (s["last"] > s["first"]) & (s.flow > 0.01)]
    flow = tables.flows(number * tables.BLOCK)[s["first"] - number * tables.BLOCK]
    assert len(tables.flows(number * tables.BLOCK)) == len(tables.people(number * tables.BLOCK))
    assert np.abs(flow / s.flow - 1).max() < 0.045

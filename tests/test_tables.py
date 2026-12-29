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


def test_every_measured_value_belongs_to_a_station():
    stations, values = tables.stations(), tables.values()
    assert values.station.isin(stations.index).all()
    assert set(values.substance) == set(tables.SUBSTANCES)
    assert (values.samples >= 6).all()
    assert (values["from"] >= 2000).all()
    assert values["rank"].between(0, 100).all()


def test_pairs_go_down_the_river():
    pairs, stations = tables.pairs(), tables.stations()
    up, down = stations.loc[pairs.up], stations.loc[pairs.down]
    assert (pairs.km > 0).all()
    assert (up["first"].to_numpy() // tables.BLOCK == down["first"].to_numpy() // tables.BLOCK).all()


@pytest.mark.parametrize(("number", "at_least"), [(1, 1.3e9), (2, 0.9e9), (4, 3.5e9), (5, 0.3e9), (6, 0.3e9), (7, 0.5e9)])
def test_the_people_of_a_region(number, at_least):
    living = tables.people(number * tables.BLOCK)
    assert at_least < living.sum() < 1.35 * at_least
    assert np.isfinite(living).all()
    assert (living >= 0).all()


def test_splits_have_everything_a_branch_needs():
    splits = tables.splits()
    assert len(splits) == 109
    assert splits.notna().all(axis=None)
    assert splits.along.between(0, 1).all()
    assert splits[splits.branch == "Waal"].flow.item() == pytest.approx(2354, abs=1)

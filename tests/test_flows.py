"""The flow of a day: a number, a list of days, or a record of regauge."""

import sys
import types

import numpy as np
import pandas as pd
import pytest

from riverwhy import flows

DAYS = pd.date_range("2023-03-01", periods=4)


def test_a_number_stays_a_number():
    assert flows.read(2.5) == 2.5
    assert flows.read(np.float32(2.5)) == 2.5
    assert flows.read(0) == 0


@pytest.mark.parametrize("flow", [-1, float("nan"), float("inf"), "2.5", True, None, [1, 2]])
def test_other_things_are_refused(flow):
    with pytest.raises((TypeError, ValueError), match="m³/s"):
        flows.read(flow)


def test_a_series_keeps_its_days_and_its_holes():
    given = pd.Series([1.0, np.nan, 3.0, 0.0], DAYS)
    pd.testing.assert_series_equal(flows.read(given), given, check_names=False)


def test_a_series_with_a_flow_below_zero():
    with pytest.raises(ValueError, match="2023-03-02"):
        flows.read(pd.Series([1.0, -2.0, 3.0, 4.0], DAYS))


def test_a_record_of_regauge():
    record = types.SimpleNamespace(days=pd.DataFrame({"flow": [1.0, 2.0, 3.0, 4.0], "low": 0.5, "high": 9.0}, DAYS))
    assert flows.read(record).tolist() == [1, 2, 3, 4]


def test_a_date_asks_regauge(monkeypatch):
    asked = {}

    def at(lat, lon, start, end, area_km2, progress):
        asked.update(lat=lat, lon=lon, start=start, end=end, area_km2=area_km2)
        return types.SimpleNamespace(days=pd.DataFrame({"flow": [2.0]}, pd.DatetimeIndex([start])))

    monkeypatch.setitem(sys.modules, "regauge", types.SimpleNamespace(at=at))
    assert flows.on("2023-03-15", 51.3, 22.7, 1260.0) == 2.0
    assert asked == {"lat": 51.3, "lon": 22.7, "start": pd.Timestamp("2023-03-15"), "end": pd.Timestamp("2023-03-15"), "area_km2": 1260.0}


def test_a_date_without_regauge_says_what_to_install(monkeypatch):
    monkeypatch.setitem(sys.modules, "regauge", None)
    with pytest.raises(ImportError, match="pip install regauge"):
        flows.on("2023-03-15", 51.3, 22.7, 1260.0)


def test_a_day_that_regauge_cannot_fill(monkeypatch):
    at = lambda *a, **k: types.SimpleNamespace(days=pd.DataFrame({"flow": [np.nan]}, pd.DatetimeIndex(["2023-03-15"])))  # noqa: E731
    monkeypatch.setitem(sys.modules, "regauge", types.SimpleNamespace(at=at))
    with pytest.raises(ValueError, match="2023-03-15"):
        flows.on("2023-03-15", 51.3, 22.7, 1260.0)


def test_something_that_is_not_a_date():
    with pytest.raises(ValueError, match="date"):
        flows.on("the day of the flood", 51.3, 22.7, 1260.0)

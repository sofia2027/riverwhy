"""The flow of a day, measured or estimated, for the share of wastewater on that day."""

from __future__ import annotations

from numbers import Real

import numpy as np
import pandas as pd


def read(flow) -> float | pd.Series:
    """A flow in m³/s: a number, a pandas Series with one value per day, or a record of regauge."""
    if hasattr(flow, "days") and isinstance(getattr(flow, "days"), pd.DataFrame):
        flow = flow.days["flow"]
    if isinstance(flow, pd.Series):
        flow = flow.astype(float)
        wrong = flow[(flow < 0) | np.isinf(flow)]
        if len(wrong):
            raise ValueError(f"A flow in m³/s can't be {wrong.iloc[0]:g}, as on {_day(wrong.index[0])}.")
        return flow
    if isinstance(flow, bool) or not isinstance(flow, (Real, np.number)):
        raise TypeError(f"A flow is a number in m³/s, a pandas Series of days or a record of regauge, not {flow!r}.")
    if not 0 <= flow < float("inf"):
        raise ValueError(f"A flow in m³/s has to be 0 or more, not {flow!r}.")
    return float(flow)


def on(date, lat: float, lon: float, area_km2: float) -> float:
    """The flow at a place on one day, which regauge estimates from the river gauges around it."""
    try:
        day = pd.Timestamp(date).normalize()
    except (ValueError, TypeError):
        day = pd.NaT
    if day is pd.NaT:
        raise ValueError(f"A date looks like 2023-03-15, not {date!r}.")
    try:
        import regauge
    except ImportError as error:
        raise ImportError("For the flow of a date, riverwhy asks regauge: pip install regauge (it needs Python 3.13 or newer). Or give the flow yourself with flow=, in m³/s.") from error
    flow = regauge.at(lat, lon, day, day, area_km2=area_km2, progress=False).days["flow"]
    flow = flow[flow.index == day].dropna()
    if flow.empty:
        raise ValueError(f"regauge found no gauge that measured the flow on {_day(day)}. Do you know the flow? Then give it with flow=, in m³/s.")
    return float(flow.iloc[0])


def _day(when) -> str:
    return f"{when:%Y-%m-%d}" if isinstance(when, pd.Timestamp) else str(when)

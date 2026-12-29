"""Numbers for reading."""

from __future__ import annotations

import numpy as np


def many(number: float, digits: int = 3) -> str:
    """A large number for reading: 583,876 becomes 584,000."""
    if number == float("inf"):
        return "endless"
    if abs(number) >= 10**digits:
        step = 10 ** (int(np.floor(np.log10(abs(number)))) - digits + 1)
        number = round(number / step) * step
    return f"{number:,.0f}"


def short(number: float) -> str:
    """A small number for reading: 0.4165 becomes 0.42."""
    if number == 0:
        return "0"
    digits = max(0, 1 - int(np.floor(np.log10(abs(number)))))
    text = f"{number:,.{digits}f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def distance(km: float) -> str:
    return f"{round(1000 * km, -1):.0f} m" if km < 0.95 else f"{km:.1f} km" if km < 9.95 else f"{km:,.0f} km"


def spot(lat: float, lon: float) -> str:
    """A point as it can be typed in again: (50.2712, 10.02)."""
    return f"({round(lat, 4):.7g}, {round(lon, 4):.7g})"

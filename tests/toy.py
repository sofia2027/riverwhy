"""A small made-up river, so that every answer can be checked by hand.

    source ── 5 km ──┐
                     ├── middle ── 10 km ──┐
    brook ─── 4 km ──┘                     ├── mouth ── 10 km ── sea
    side ──── 6 km ── lower side ─ 5 km ───┘

A second river, the branch, starts on the map as a stream of its own. In reality it leaves the piece "middle" 4 km
above the lower end of that piece, and has 12 km to go until its end on the map.
The numbers are those of gaugelink: what flows to a piece has numbers from ``first`` up to, but not including, ``last``.
"""

import numpy as np
import pandas as pd

BLOCK = 20_000_000  # Europe
#         first last km_below length  flow  people on this piece
PIECES = {
    "mouth": (0, 6, 0.0, 10.0, 10.0, 1000),
    "middle": (1, 4, 10.0, 10.0, 6.0, 2000),
    "source": (2, 3, 20.0, 5.0, 2.0, 500),
    "brook": (3, 4, 20.0, 4.0, 1.0, 100),
    "lower side": (4, 6, 10.0, 5.0, 3.0, 3000),
    "side": (5, 6, 15.0, 6.0, 1.5, 0),
    "branch": (6, 7, 0.0, 8.0, 0.5, 400),
}
SPLIT = {"river": "Toy", "branch": "Branch", "first": BLOCK + 1, "last": BLOCK + 4, "km": 14.0, "starts": BLOCK + 6, "starts_km": 12.0, "along": 0.6, "flow": 6.0, "drains": 600.0}


def spot(piece: str, along: float = 1.0) -> dict:
    """The numbers of a place on a piece: ``along`` is 0 at its upper end and 1 at its lower end."""
    first, last, below, length, flow, _ = PIECES[piece]
    return {"first": BLOCK + first, "last": BLOCK + last, "km": below + (1 - along) * length, "along": along, "flow": flow, "drains": 100.0 * flow}


def people() -> np.ndarray:
    return np.array([p[5] for p in PIECES.values()], float)


def plants() -> pd.DataFrame:
    """Five plants. "Low" lies on the mouth, "Mid" and "Mid 2" on the middle, "Side" on the side stream, "Source" at the top."""
    rows = [
        ("Low", "mouth", 0.5, 800, 86.4, 2),
        ("Mid", "middle", 0.3, 3000, 8640.0, 3),
        ("Mid 2", "middle", 0.8, 500, 864.0, 1),
        ("Side", "side", 0.5, 1500, 4320.0, 2),
        ("Source", "source", 0.5, 200, 43.2, 2),
    ]
    table = pd.DataFrame([{"id": i + 1, "name": n, "country": "Toyland", "lat": 50 + i / 100, "lon": 10.0, "served": s, "m3": m, "level": v, "km_to_river": 0.2, "guess": "", "sea": n == "Low",
                           **{k: x for k, x in spot(p, a).items() if k in ("first", "km", "flow")}} for i, (n, p, a, s, m, v) in enumerate(rows)])
    return table.sort_values(["first", "km"], ignore_index=True)


def splits() -> pd.DataFrame:
    return pd.DataFrame([SPLIT])

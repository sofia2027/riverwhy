"""Step 3: put the measured stations on their rivers with gaugelink.

    python tools/stations.py <data folder> [region ...]

It needs net_<region>.parquet of step 1 and sites.parquet of step 2, and writes stations.parquet.
"""

import sys
from pathlib import Path

import gaugelink
import pandas as pd
from gaugelink import regions


def on_rivers(sites: pd.DataFrame, region: str, data: Path) -> pd.DataFrame:
    placed = pd.DataFrame(gaugelink.place(sites, region)).drop(columns="geometry")
    placed = placed[placed.river_id.notna()].set_index("station_id")
    net = pd.read_parquet(data / f"net_{region}.parquet", columns=["id", "flow", "length", "km_below"]).set_index("id").loc[placed.river_id.astype("int64")]
    along = 1 - (placed.km_to_mouth.to_numpy() - net.km_below.to_numpy()) / net.length.to_numpy()
    print(f"{region}: {len(sites):,} stations, {(placed.sure != 'none').sum():,} on a river", flush=True)
    return placed.assign(flow=net.flow.to_numpy(), along=along.clip(0, 1), region=region)


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    everything = pd.read_parquet(folder / "sites.parquet")
    everything = everything[everything.latitude.abs().le(90) & everything.longitude.abs().le(180)].reset_index(drop=True)
    parts = regions.split(everything.latitude.to_numpy(float), everything.longitude.to_numpy(float))
    asked = sys.argv[2:] or list(parts)
    pd.concat([on_rivers(everything.iloc[parts[name]], name, folder) for name in asked if len(parts.get(name, []))]).to_parquet(folder / "stations.parquet")

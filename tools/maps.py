"""Step 1: the river map of every region as plain tables, with the wastewater plants on it.

    python tools/maps.py <data folder> <HydroWASTE_v10.csv> [region ...]

It writes for each region
    net_<region>.parquet      all pieces of river, with the numbers of gaugelink that say what lies above what
    near_<region>.parquet     every plant with all pieces of river within 5 km
    outlet_<region>.parquet   the place where HydroWASTE lets each plant's water into the river
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyhydrosheds
from gaugelink import rivers

BLOCK = 10**7  # HydroRIVERS gives each region a block of ten million numbers


def maps(region: str, data: Path, waste: pd.DataFrame) -> None:
    river_map = pyhydrosheds.rivers(region, progress=False)
    number = rivers.number(river_map)
    net = pd.DataFrame({
        "id": river_map.HYRIV_ID.astype("int64"), "down": river_map.NEXT_DOWN.astype("int64"),
        "first": number.first, "last": number.last, "km_below": number.km_below.round(2),
        "length": river_map.LENGTH_KM.astype(float), "catch": river_map.CATCH_SKM.astype(float), "upland": river_map.UPLAND_SKM.astype(float),
        "flow": river_map.DIS_AV_CMS.astype(float),
    })
    net.to_parquet(data / f"net_{region}.parquet", index=False)

    west, south, east, north = river_map.total_bounds
    block = net.id.min() // BLOCK
    no_river = waste.HYRIV_ID.isna() & waste.LON_WWTP.between(west, east) & waste.LAT_WWTP.between(south, north)
    waste = waste[(waste.HYRIV_ID // BLOCK == block) | no_river].reset_index(drop=True)

    near = rivers.near(river_map, waste.LAT_WWTP.to_numpy(float), waste.LON_WWTP.to_numpy(float))
    on_net(near, net).assign(waste_id=waste.WASTE_ID.to_numpy()[near.row], upland=net.upland.to_numpy()[near.piece]).drop(columns="row").to_parquet(data / f"near_{region}.parquet", index=False)

    outlet = rivers.near(river_map, waste.LAT_OUT.to_numpy(float), waste.LON_OUT.to_numpy(float))
    its_piece = pd.Index(net.id).get_indexer(waste.HYRIV_ID.fillna(-1).astype("int64"))
    outlet = outlet[outlet.piece.to_numpy() == its_piece[outlet.row]]
    on_net(outlet, net).assign(waste_id=waste.WASTE_ID.to_numpy()[outlet.row]).drop(columns="row").to_parquet(data / f"outlet_{region}.parquet", index=False)
    print(f"{region}: {len(net):,} pieces of river and {len(waste):,} plants, {near.row.nunique():,} of them within 5 km of a river", flush=True)


def on_net(found: pd.DataFrame, net: pd.DataFrame) -> pd.DataFrame:
    """The numbers of the piece, and how far it is from the point to the river's mouth."""
    piece = net.iloc[found.piece]
    return found.assign(first=piece["first"].to_numpy(), last=piece["last"].to_numpy(), flow=piece.flow.to_numpy(),
                        km_to_mouth=piece.km_below.to_numpy() + (1 - found.along.to_numpy()) * piece.length.to_numpy())


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    plants = pd.read_csv(sys.argv[2], low_memory=False)
    for name in sys.argv[3:] or pyhydrosheds.REGIONS:
        maps(name, folder, plants)

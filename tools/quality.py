"""Step 2: the measured values of the archive GRQA as small tables.

    python tools/quality.py <data folder> <GRQA_data_v1.4.zip> [code ...]

The zip is at https://doi.org/10.5281/zenodo.15335450. Values since 2000 count, and stations with at least 6 of them.
It writes
    grqa_<code>.parquet   every value with its date and station
    values.parquet        one line per station and substance: how many values, the middle one, a high and a low one, and
                          ``limit``: True if the middle one is only the smallest amount that the lab can measure
    sites.parquet         one line per station
"""

import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

CODES = ["NH4N", "TAN", "TP", "BOD5", "NO3N", "DO"]
SINCE, LEAST = 2000, 6
SITE = ["source", "site_id", "site_name", "site_country", "lat_wgs84", "lon_wgs84", "upstream_basin_area"]


def read(archive: zipfile.ZipFile, code: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """All values of one substance, and its stations."""
    values, sites = [], []
    with archive.open(next(name for name in archive.namelist() if name.endswith(f"/{code}_GRQA.csv") or name == f"{code}_GRQA.csv")) as file:
        for part in pd.read_csv(file, sep=";", chunksize=400_000, dtype=str, on_bad_lines="skip"):
            part = part[part.obs_date.str[:4] >= str(SINCE)]
            part = part.assign(site=part.source + ":" + part.site_id, date=pd.to_datetime(part.obs_date, errors="coerce"), value=pd.to_numeric(part.obs_value, errors="coerce").astype("float32"), below=part.detection_limit_flag == "<")
            values.append(part.loc[part.value >= 0, ["site", "date", "value", "below"]])
            sites.append(part[["site", *SITE]].drop_duplicates("site"))
    return pd.concat(values, ignore_index=True), pd.concat(sites).drop_duplicates("site")


def at_limit(values: pd.DataFrame, by: str) -> pd.Series:
    """Is the middle value of each group only the smallest amount that the lab can measure?

    Many sources mark such samples. Others don't, but then at least half of the samples have the same smallest value.
    """
    smallest = values.value <= values.groupby(by).value.transform("min")
    return (values.below | smallest).groupby(values[by]).mean() >= 0.5


def middles(values: pd.DataFrame, code: str) -> pd.DataFrame:
    by_site = values.assign(year=values.date.dt.year).groupby("site")
    table = pd.DataFrame({"n": by_site.size(), "mid": by_site.value.median(), "high": by_site.value.quantile(0.9), "low": by_site.value.quantile(0.1), "first": by_site.year.min(), "last": by_site.year.max(), "limit": at_limit(values, "site")})
    return table[table.n >= LEAST].reset_index().assign(what=code)


def sites_of(tables: list[pd.DataFrame]) -> pd.DataFrame:
    """The stations in the form that gaugelink reads."""
    site = pd.concat(tables).drop_duplicates("site")
    area = pd.to_numeric(site.upstream_basin_area, errors="coerce")
    return pd.DataFrame({
        "station_id": site.site, "agency": site.source, "station_name": site.site_name, "country": site.site_country,
        "latitude": pd.to_numeric(site.lat_wgs84, errors="coerce"), "longitude": pd.to_numeric(site.lon_wgs84, errors="coerce"),
        "drainage_area_km2": area / np.where(site.source == "GLORICH", 1e6, 1.0),  # GLORICH's areas are in m²
    }).reset_index(drop=True)


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    found, stations = [], []
    with zipfile.ZipFile(sys.argv[2]) as grqa:
        for substance in sys.argv[3:] or CODES:
            measured, places = read(grqa, substance)
            measured.to_parquet(folder / f"grqa_{substance}.parquet", index=False)
            found.append(middles(measured, substance))
            stations.append(places[places.site.isin(found[-1].site)])
            print(f"{substance}: {len(measured):,} values, {len(found[-1]):,} stations with {LEAST} or more", flush=True)
    pd.concat(found, ignore_index=True).to_parquet(folder / "values.parquet", index=False)
    sites_of(stations).to_parquet(folder / "sites.parquet", index=False)

"""Last step of making the data: pack everything into the small tables that travel with the library.

    python tools/pack.py <data folder> <HydroWASTE_v10.csv> <splits.csv of gaugelink> [people | rest]

The data folder has what the other steps leave there, see tools/README.md. All numbers of river
pieces are those of gaugelink 0.3.
"""

import lzma
import re
import sys
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).parents[1] / "src" / "riverwhy" / "data"
REGIONS = ["africa", "europe", "siberia", "asia", "australasia", "south_america", "north_america", "arctic", "greenland"]  # in the order of their numbers
STEP = 1.07  # people are kept as powers of this number
NOT_RUNNING = ["Closed", "Decommissioned", "Non-Operational", "Projected", "Proposed", "Under Construction"]
LEVELS = {"Primary": 1, "Secondary": 2, "Advanced": 3}
SUBSTANCES = {"ammonium": ["NH4N", "TAN"], "phosphorus": ["TP"], "BOD": ["BOD5"], "nitrate": ["NO3N"], "oxygen": ["DO"]}
CODES = {
    "PL": "Poland", "IT": "Italy", "FR": "France", "NO": "Norway", "LT": "Lithuania", "DE": "Germany", "EL": "Greece", "NL": "Netherlands",
    "IE": "Ireland", "EE": "Estonia", "CH": "Switzerland", "SE": "Sweden", "AT": "Austria", "FI": "Finland", "BG": "Bulgaria", "PT": "Portugal",
    "LV": "Latvia", "BE": "Belgium", "ME": "Montenegro", "HR": "Croatia", "XK": "Kosovo", "RS": "Serbia", "CY": "Cyprus", "SI": "Slovenia",
    "MK": "North Macedonia", "MT": "Malta", "SK": "Slovakia", "IS": "Iceland", "USA": "United States", "United States of America (the)": "United States",
    "Netherlands (the)": "Netherlands", "SWEDEN": "Sweden", "Macedonia (the former Yugoslav Republic of)": "North Macedonia", "Macedonia": "North Macedonia",
    "Rep. Congo": "Congo", "Swaziland": "Eswatini", "Palestina": "Palestine", "India, Pakistan, Bangladesh, China or Nepal": np.nan,
}


def write(table: pd.DataFrame, name: str) -> None:
    text = table.to_csv(index=False, lineterminator="\n")
    (OUT / name).write_bytes(lzma.compress(text.encode("utf-8"), preset=9 | lzma.PRESET_EXTREME))
    print(f"{name}: {len(table):,} rows, {(OUT / name).stat().st_size / 1e6:.2f} MB")


def people(data: Path) -> None:
    """The people on the land of every river piece, one byte per piece."""
    parts, nets = [], {}
    for number, region in enumerate(REGIONS):
        net = nets[region] = pd.read_parquet(data / f"net_{region}.parquet", columns=["first", "catch", "length"])
        squares = pd.read_parquet(data / f"people_{region}.parquet")
        width = (net.catch / (2 * net.length.clip(lower=0.1))).to_numpy()[squares.piece.to_numpy()]
        squares = squares[squares.km <= np.maximum(1.0, 3 * width)]  # further away it is the coast or land without a river
        parts.append(squares.assign(region=number))
        print(f"{region}: {squares.who.sum() / 1e6:,.1f} million people", flush=True)
    squares = pd.concat(parts, ignore_index=True).sort_values("km", kind="stable").drop_duplicates("square")  # at a border the nearer river counts
    print(f"together {squares.who.sum() / 1e6:,.1f} million people")
    for number, region in enumerate(REGIONS):
        first = nets[region]["first"].to_numpy()
        mine = squares[squares.region == number]
        living = np.bincount(first[mine.piece.to_numpy()] - first.min(), weights=mine.who.to_numpy(float), minlength=len(first))
        code = np.where(living < 0.5, 0, np.round(np.log(np.maximum(living, 1)) / np.log(STEP)) + 1)
        assert code.max() < 256 and len(np.unique(first)) == len(first) and first.min() == (number + 1) * 10_000_000
        (OUT / f"people_{region}.xz").write_bytes(lzma.compress(code.astype("u1").tobytes(), preset=9 | lzma.PRESET_EXTREME))
        back = np.where(code == 0, 0, STEP ** (code - 1)).sum()
        print(f"{region}: {len(first):,} pieces, {living.sum():,.0f} people, kept as {back:,.0f}", flush=True)


def plants(data: Path, hydrowaste: str) -> None:
    waste = pd.read_csv(hydrowaste, low_memory=False).set_index("WASTE_ID")
    found = []
    for region in REGIONS:
        near = pd.read_parquet(data / f"near_{region}.parquet").sort_values(["waste_id", "km"]).drop_duplicates("waste_id")
        outlet = pd.read_parquet(data / f"outlet_{region}.parquet")
        near["at"] = "nearest"
        found += [near, outlet[~outlet.waste_id.isin(near.waste_id)].assign(at="outlet", km=np.nan)]  # no river within 5 km: the outlet of HydroWASTE
    found = pd.concat(found).sort_values(["at", "km"]).drop_duplicates("waste_id").set_index("waste_id")
    spot = found.reindex(waste.index)
    guess = [", ".join(n for n, g in zip(("people", "water", "level"), row) if g) for row in zip(waste.QUAL_POP >= 3, waste.QUAL_WASTE == 4, waste.QUAL_LEVEL == 2)]
    table = pd.DataFrame({
        "id": waste.index, "name": tidy(waste.WWTP_NAME), "country": waste.COUNTRY.replace(CODES),
        "lat": waste.LAT_WWTP.round(4), "lon": waste.LON_WWTP.round(4), "runs": (~waste.STATUS.isin(NOT_RUNNING)).astype(int), "status": waste.STATUS.where(waste.STATUS != "Not Reported"),
        "served": waste.POP_SERVED.round().astype(int), "m3": waste.WASTE_DIS.round(1), "level": waste.LEVEL.map(LEVELS), "guess": guess, "sea": waste.COAST_10KM.fillna(0).astype(int),
        "km_to_river": spot.km.round(2), "first": spot["first"].fillna(-1).astype(int), "km": spot.km_to_mouth.round(2), "flow": spot.flow.round(3),
    })
    write(table.sort_values(["first", "km", "id"]), "plants.csv.xz")


def tidy(names: pd.Series) -> pd.Series:
    """Names with single spaces, and with letters where a source has the codes of Windows for them."""
    names = names.str.replace("[\x80-\x9f]", lambda m: m[0].encode("latin-1").decode("cp1252", "ignore"), regex=True)
    return names.str.replace(r"\s+", " ", regex=True).str.strip()


def words(name) -> set:
    """The words of a station's name that can be the name of a river."""
    common = "river rio riviere fiume torrente rzeka creek near above below upstream downstream station bridge road pont ponte most weir confluence between from after before " \
             "with aval amont the and per sur bei nad pod przy ujscie town city farm drift dam canal canale kanal county state highway"
    plain = unicodedata.normalize("NFKD", str(name).casefold().replace("ł", "l").replace("ß", "ss"))
    return {w for w in re.findall(r"[^\W\d_]{4,}", "".join(c for c in plain if not unicodedata.combining(c))) if w not in common.split()}


def stations(data: Path) -> None:
    world = pd.read_parquet(data / "world.parquet")
    world = world[world["sure"] != "none"]
    values = pd.read_parquet(data / "values.parquet")
    long = []
    for substance, codes in SUBSTANCES.items():
        v = values[values.what.isin(codes) & values.site.isin(world.index)].sort_values("n", ascending=False).drop_duplicates("site").copy()  # of two series the longer one
        v["substance"], v["worst"] = substance, v.low if substance == "oxygen" else v.high
        order = (-v.mid if substance == "oxygen" else v.mid).round(4)
        v["rank"] = (100 * (order.rank(method="average") - 0.5) / len(v)).round(1)
        long.append(v)
    long = pd.concat(long)
    world = world[world.index.isin(long.site)].sort_index()
    row = pd.Series(range(len(world)), world.index)
    write(pd.DataFrame({
        "id": world.index, "name": tidy(world.station_name), "country": world.country.replace(CODES), "lat": world.latitude.round(5), "lon": world.longitude.round(5),
        "sure": world["sure"], "site": pd.factorize(world.region + " " + world.site.astype(str))[0], "km_to_river": world.km_to_river.round(2), "first": world.branch_first.astype(int), "last": world.branch_last.astype(int), "km": world.km_to_mouth.round(2),
        "along": world.along.round(3), "flow": world.flow.round(3), "drains": world.drains_km2.round(1),
    }), "stations.csv.xz")
    write(pd.DataFrame({"station": long.site.map(row), "substance": long.substance, "samples": long.n, "middle": long.mid.round(4), "worst": long.worst.round(4), "from": long["first"], "to": long["last"], "rank": long["rank"]}).sort_values(["station", "substance"]), "values.csv.xz")
    pairs = pd.read_parquet(data / "pairs.parquet")
    pairs = pairs[pairs.up.isin(row.index) & pairs.down.isin(row.index)]
    same = [int(bool(words(a) & words(b))) for a, b in zip(pairs.station_name_u, pairs.station_name_d)]
    write(pd.DataFrame({"up": pairs.up.map(row), "down": pairs.down.map(row), "km": pairs.km.round(2), "same": same, "substance": pairs.what, "from": pairs["first"], "to": pairs["last"], "samples_up": pairs.n_u, "samples_down": pairs.n_d, "middle_up": pairs.mid_u.round(4), "middle_down": pairs.mid_d.round(4)}).sort_values(["down", "km", "substance"]), "pairs.csv.xz")
    at = np.linspace(0, 100, 201)
    ranks = pd.DataFrame({"rank": at, **{s: np.percentile(long[long.substance == s].mid, 100 - at if s == "oxygen" else at).round(4) for s in SUBSTANCES}})
    ranks.to_csv(OUT / "ranks.csv", index=False, lineterminator="\n")


def splits(data: Path, file: str) -> None:
    """The splits of gaugelink, with what the map says about the river at that point."""
    known, rows = pd.read_csv(file), []
    for region, group in known.groupby("region"):
        net = pd.read_parquet(data / f"net_{region}.parquet", columns=["id", "flow", "length", "km_below", "upland", "catch"]).set_index("id").loc[group.river_id]
        along = (1 - (group.leaves_km.to_numpy() - net.km_below.to_numpy()) / net.length.to_numpy()).clip(0, 1)
        rows.append(pd.DataFrame({"river": group.river, "branch": group.branch, "first": group.leaves_first, "last": group.leaves_last, "km": group.leaves_km, "starts": group.starts_first, "starts_km": group.starts_km,
                                  "along": along.round(3), "flow": net.flow.to_numpy(), "drains": (net.upland.to_numpy() - (1 - along) * net["catch"].to_numpy()).round(1)}))
    table = pd.concat(rows).sort_index()
    table.to_csv(OUT / "splits.csv", index=False, lineterminator="\n")
    print(f"splits.csv: {len(table)} rows")


if __name__ == "__main__":
    folder, what = Path(sys.argv[1]), sys.argv[4:] or ["people", "rest"]
    OUT.mkdir(parents=True, exist_ok=True)
    if "people" in what:
        people(folder)
    if "rest" in what:
        plants(folder, sys.argv[2])
        stations(folder)
        splits(folder, sys.argv[3])

"""Last step of making the data: pack everything into the small tables that travel with the library.

    python tools/pack.py <data folder> <HydroWASTE_v10.csv> <splits.csv of gaugelink> [people | flows | rest | checks]

The data folder has what the other steps leave there, see tools/README.md. All numbers of river
pieces are those of gaugelink 0.3.
"""

import lzma
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyhydrosheds
from gaugelink import names as gaugelink_names

OUT = Path(__file__).parents[1] / "src" / "riverwhy" / "data"
REGIONS = ["africa", "europe", "siberia", "asia", "australasia", "south_america", "north_america", "arctic", "greenland"]  # in the order of their numbers
PEOPLE_STEP = 1.07  # people are kept as powers of this number, in one byte
FLOW_STEP, LEAST_FLOW = 1.08, 0.001  # and flow as powers of this one, from 0.001 m³/s
NOT_RUNNING = ["Closed", "Decommissioned", "Non-Operational", "Projected", "Proposed", "Under Construction"]
SCALE = np.linspace(0, 100, 201)  # from the cleanest station to the dirtiest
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
        code = np.where(living < 0.5, 0, np.round(np.log(np.maximum(living, 1)) / np.log(PEOPLE_STEP)) + 1)
        assert code.max() < 256 and len(np.unique(first)) == len(first) and first.min() == (number + 1) * 10_000_000
        (OUT / f"people_{region}.xz").write_bytes(lzma.compress(code.astype("u1").tobytes(), preset=9 | lzma.PRESET_EXTREME))
        back = np.where(code == 0, 0, PEOPLE_STEP ** (code - 1)).sum()
        print(f"{region}: {len(first):,} pieces, {living.sum():,.0f} people, kept as {back:,.0f}", flush=True)


def flows(data: Path) -> None:
    """The average flow of every river piece, one byte per piece."""
    for region in REGIONS:
        net = pd.read_parquet(data / f"net_{region}.parquet", columns=["first", "flow"]).sort_values("first")
        flow = net.flow.to_numpy()
        code = np.where(flow < LEAST_FLOW / 2, 0, np.round(np.log(np.maximum(flow, LEAST_FLOW) / LEAST_FLOW) / np.log(FLOW_STEP)) + 1)
        assert code.max() < 256
        (OUT / f"flow_{region}.xz").write_bytes(lzma.compress(code.astype("u1").tobytes(), preset=9 | lzma.PRESET_EXTREME))
        print(f"{region}: flow of {len(flow):,} pieces, up to {flow.max():,.0f} m³/s", flush=True)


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
        "id": waste.index, "name": tidy(waste.WWTP_NAME).mask(waste.COUNTRY == "China", "a plant in " + tidy(waste.WWTP_NAME)),  # China's names are provinces
        "country": waste.COUNTRY.replace(CODES),
        "lat": waste.LAT_WWTP.round(4), "lon": waste.LON_WWTP.round(4), "runs": (~waste.STATUS.isin(NOT_RUNNING)).astype(int), "status": waste.STATUS.where(waste.STATUS != "Not Reported"),
        "served": waste.POP_SERVED.round().astype(int), "m3": waste.WASTE_DIS.round(1), "level": waste.LEVEL.map(LEVELS), "guess": guess, "sea": waste.COAST_10KM.fillna(0).astype(int),
        "km_to_river": spot.km.round(2), "first": spot["first"].fillna(-1).astype(int), "km": spot.km_to_mouth.round(2), "flow": spot.flow.round(3),
    })
    write(table.sort_values(["first", "km", "id"]), "plants.csv.xz")


NO_NAME = ["see nametext", "no international name"]  # what Waterbase has where a name is missing


def tidy(names: pd.Series) -> pd.Series:
    """Names with single spaces, and with letters where a source has the codes of Windows for them."""
    names = names.str.replace("[\x80-\x9f]", lambda m: m[0].encode("latin-1").decode("cp1252", "ignore"), regex=True)
    return names.str.replace(r"\s+", " ", regex=True).str.strip()


def rivers_in(names: pd.Series, country: pd.Series) -> list[str]:
    """The river in the name of a station: "LA SEINE A PARIS" is on the seine. "" if the name doesn't say it."""
    names = names.fillna("")
    found = pd.Series(gaugelink_names.read(np.full(len(names), ""), names.to_numpy(object)), names.index)
    before = names.str.extract(r"^([^\d,(]{3,}?) - ")[0]  # in Poland and Italy a name is "river - place"
    found = found.mask(country.isin(["Poland", "Italy"]) & before.notna(), before)
    comma = names.str.extract(r"^([^\d,(]{3,}?), ")[0]  # in Germany "river, place"
    found = found.mask((country == "Germany") & comma.notna(), comma)
    after = names.str.extract(r"(?i)\bon (?:the )?([^,(/]{3,})")[0]  # and in South Africa often "place on river"
    found = found.mask((country == "South Africa") & after.notna(), after)
    words = found.fillna("").map(gaugelink_names.plain).str.replace(r"rivier\b", "", regex=True).str.findall(r"[^\W\d_]{3,}(?![\w])")
    common = {"river", "rio", "the", "and", "creek", "canal", "dam", "downstream", "upstream", "confluence"}
    return [" ".join(w for w in own if w not in common) for own in words]


def stems(data: Path, region: str) -> pd.Series:
    """For every piece the lowest piece of its river. At a confluence, the branch with the most land goes on."""
    net = pd.read_parquet(data / f"net_{region}.parquet", columns=["id", "down", "first", "upland"])
    below = pd.Index(net.id).get_indexer(net.down)
    largest = net.assign(below=below).sort_values(["below", "upland", "first"], ascending=[True, False, True]).drop_duplicates("below")
    goes_on = np.zeros(len(net), bool)
    goes_on[largest.index[largest.below >= 0]] = True
    lowest = np.where(goes_on, below, np.arange(len(net)))
    while (lowest[lowest] != lowest).any():
        lowest = lowest[lowest]
    first = net["first"].to_numpy()
    return pd.Series(first[lowest], first)


def stations(data: Path) -> None:
    world = pd.read_parquet(data / "stations.parquet")
    world = world[world["sure"] != "none"]
    moved = pd.read_parquet(data / "moved.parquet").set_index("id") if (data / "moved.parquet").exists() else None  # see second_look.py
    if moved is not None:
        world = world[~world.index.isin(moved.index[moved["first"].isna()])]
    values = pd.read_parquet(data / "values.parquet")
    long, scales = [], {}
    for substance, codes in SUBSTANCES.items():
        v = values[values.what.isin(codes) & values.site.isin(world.index)].sort_values("n", ascending=False).drop_duplicates("site").copy()  # of two series the longer one
        v["substance"], v["worst"], sign = substance, v.low if substance == "oxygen" else v.high, -1 if substance == "oxygen" else 1
        v["limit"] &= substance != "oxygen"
        known = v.mid.where(~v.limit, v.mid / 2)  # less than the lab can measure: half of that on the scale
        scales[substance] = np.percentile(sign * known, SCALE).round(4) * sign
        order = (sign * known).round(4)
        most = 100 * np.searchsorted(np.sort(order), v.mid.round(4), "right") / len(v)  # such a station can be anywhere below its limit
        v["rank"] = (100 * (order.rank(method="average") - 0.5) / len(v)).where(~v.limit, most).round(1)
        useless = v.limit & (v["rank"] >= 50)  # "below 0.2 mg/l" can be clean or quite dirty
        print(f"{substance}: {len(v):,} stations. At {v.limit.sum():,} the middle value is below what the lab can measure, and at {useless.sum():,} of them this says nothing")
        long.append(v[~useless])
    long = pd.concat(long)
    world = world[world.index.isin(long.site)].sort_index()
    row = pd.Series(range(len(world)), world.index)
    stem = pd.concat([stems(data, region) for region in world.region.unique()])[world.branch_first.astype(int)].to_numpy()
    table = pd.DataFrame({
        "id": world.index, "name": tidy(world.station_name).mask(world.station_name.str.casefold().isin(NO_NAME), ""), "country": world.country.replace(CODES), "lat": world.latitude.round(5), "lon": world.longitude.round(5),
        "sure": world["sure"], "site": pd.factorize(world.region + " " + world.site.astype(str))[0], "km_to_river": world.km_to_river.round(2), "first": world.branch_first.astype(int), "last": world.branch_last.astype(int), "km": world.km_to_mouth.round(2),
        "along": world.along.round(3), "flow": world.flow.round(3), "drains": world.drains_km2.round(1),
        "stem": stem, "river": rivers_in(tidy(world.station_name), world.country.replace(CODES)),
    }).set_index("id")
    if moved is not None:
        new = moved.dropna(subset="first").reindex(table.index).dropna(subset="first").drop(columns="river_there")
        for column in new:
            table.loc[new.index, column] = new[column].astype(table[column].dtype)
        table.loc[new.index, "site"] = table.site.max() + 1 + np.arange(len(new))
    write(table.reset_index(), "stations.csv.xz")
    write(pd.DataFrame({"station": long.site.map(row), "substance": long.substance, "samples": long.n, "middle": long.mid.round(4), "worst": long.worst.round(4), "from": long["first"], "to": long["last"], "rank": long["rank"], "limit": long.limit.astype(int)}).sort_values(["station", "substance"]), "values.csv.xz")
    pd.DataFrame({"rank": SCALE, **scales}).to_csv(OUT / "ranks.csv", index=False, lineterminator="\n")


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


def middles(data: Path, region: str) -> pd.DataFrame:
    """The middle of the 1,000 river pieces with the most land above them."""
    net = pd.read_parquet(data / f"net_{region}.parquet", columns=["id", "first", "last", "upland", "length"])
    net = net[net.length > 1].nlargest(1000, "upland").set_index("id")
    lines = pyhydrosheds.rivers(region, progress=False).set_index("HYRIV_ID").geometry.loc[net.index]
    points = lines.interpolate(0.5, normalized=True)
    return net.assign(lat=points.y, lon=points.x, along=0.5)


def checks(data: Path) -> None:
    """Three points on large rivers of each map. riverwhy sees by them that the numbers of the map are still the same."""
    found = []
    for region in REGIONS:
        near = pd.read_parquet(data / f"near_{region}.parquet", columns=["lat", "lon", "along", "first", "last", "upland"])
        if near.empty:  # Greenland has no plants, so take the middle of its river pieces
            near = middles(data, region)
        near = near[near.along.between(0.3, 0.7)].sort_values("upland", ascending=False).drop_duplicates("first")
        chosen = []
        for point in near.itertuples(index=False):
            if all(point.last <= c.first or c.last <= point.first for c in chosen):  # each on a river of its own
                chosen.append(point)
            if len(chosen) == 3:
                break
        found.append(pd.DataFrame(chosen).assign(region=region))
    table = pd.concat(found)[["region", "lat", "lon", "first", "last"]].round(6).astype({"first": int, "last": int})
    table.to_csv(OUT / "checks.csv", index=False, lineterminator="\n")
    print("checks", len(table))


if __name__ == "__main__":
    folder, what = Path(sys.argv[1]), sys.argv[4:] or ["people", "flows", "rest", "checks"]
    OUT.mkdir(parents=True, exist_ok=True)
    if "people" in what:
        people(folder)
    if "flows" in what:
        flows(folder)
    if "rest" in what:
        plants(folder, sys.argv[2])
        stations(folder)
        splits(folder, sys.argv[3])
    if "checks" in what:
        checks(folder)

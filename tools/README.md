# How the tables are made

riverwhy comes with these tables in `src/riverwhy/data`, 12 MB in all:

| file | what is in it |
|---|---|
| `plants.csv.xz` | the 58,502 wastewater plants of HydroWASTE, each on its river |
| `stations.csv.xz` | the measured stations of GRQA, each on its river |
| `values.csv.xz` | what was measured there: the middle value, a bad day, the years |
| `pairs.csv.xz` | every station with the next one up the same river, compared in the same years |
| `people_<region>.xz` | how many people live on the land of each piece of river, one byte per piece |
| `flow_<region>.xz` | the average flow of each piece of river, one byte per piece |
| `splits.csv` | where a river divides, from gaugelink |
| `ranks.csv` | which value is dirtier than how many of 100 stations |
| `chances.csv`, `limits.csv` | how often such a place is dirty, and how large a common difference is |
| `checks.csv` | three points per region, to notice when the river map has changed |
| `LICENSES.md` | whose data this is, and on which terms |

The scripts here make them. You only need them to renew the tables, or to check them.

## What to load first

- **HydroWASTE:** `HydroWASTE_v10.csv` from [figshare](https://doi.org/10.6084/m9.figshare.14847786.v1), CC BY 4.0
- **GRQA:** `GRQA_data_v1.4.zip` from [Zenodo](https://doi.org/10.5281/zenodo.15335450), CC BY 4.0
- **the river maps** load by themselves with pyhydrosheds, 0.5 GB, and **the people** with waterneed

```
pip install -e ".[test]" pyarrow shapely waterneed
```

## The steps

`build` is a folder of your choice. In the end it holds about 2 GB.

| | makes | minutes |
|---|---|---|
| `python tools/maps.py build HydroWASTE_v10.csv` | the river maps as plain tables, and the plants on them | 6 |
| `python tools/quality.py build GRQA_data_v1.4.zip` | the measured values | 6 |
| `python tools/stations.py build` | the stations on their rivers | 4 |
| `python tools/people.py build` | each square of 1 km with its nearest piece of river | 25 |
| `python tools/pack.py build HydroWASTE_v10.csv splits.csv` | the tables of the library. `splits.csv` is in the folder of gaugelink | 5 |
| `python tools/second_look.py build` | `moved.parquet`: stations that are on the wrong river | 1 |
| `python tools/pack.py build HydroWASTE_v10.csv splits.csv rest` | the stations again, with that | 1 |
| `python tools/pairs.py build` | `pairs.csv.xz` | 2 |
| `python benchmarks/what_explains.py --write` | `chances.csv` and `limits.csv` | 1 |

These are the minutes on a laptop when the files are there. Several regions can run at the same time: `maps.py` and `people.py`
take their names as well, such as `python tools/people.py build africa europe`.

`python tools/pictures.py build` draws the picture of the guide. It also needs geopandas, matplotlib and pillow.

## Decisions

- **Where does a plant's water go?** To the nearest piece of river, within 5 km. HydroWASTE has an outlet for each plant too, but
  with it the plants explain less of the ammonium at Europe's stations. Seven rules were compared. The outlet is only used for plants
  without a river within 5 km.
- **Is a plant right next to a station above it or below?** The map often puts it a little below, and the pipe ends above. The samples show
  it: at 22 pairs of stations, the only plant comes to the river at most 250 m below the lower station. At 7 of them, ammonium
  is clearly higher there than at the upper one, and phosphorus at 8 of 29. Without a plant nearby it's 9 of 100 for both. From
  250 m on, there's no difference. So a plant up to 250 m below a place counts as above it.
- **Which people live above a place?** Each square of 1 km goes to its nearest piece of river, up to 1 km away, or three times
  the width of the land that belongs to that piece if this is more. The rest is coast, or land without a river.
- **Which years?** Measured values since 2000, and only stations with at least 6 of them. The middle value stands for a station.
- **Which stations are compared?** Two stations on the same river with samples in the same years, at least 6 at each of
  them. If there are none, two with at most 3 years between them. They are marked, and only larger steps count.
- **Stations on the wrong river.** Many stations are on a small stream, right before it joins a large river. If the other
  stations on that river share a name, and none has the name of this station, it moves to the stream next to it, up to 500 m
  away. If the map has none, it's left out.
- **Nothing in the data is corrected.** If a number looks odd, the answer says so.

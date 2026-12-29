<div align="center">

<img src="https://raw.githubusercontent.com/sofia2027/riverwhy/main/docs/media/logo.png" width="120" alt="A drop of water with a question mark in it that looks like a river. Its dot is yellow.">

# riverwhy

**Why is this river dirty?**

[![PyPI](https://img.shields.io/pypi/v/riverwhy?style=flat-square&label=PyPI&color=1E6FA8)](https://pypi.org/project/riverwhy/)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-1E6FA8?style=flat-square)](https://www.python.org/)
[![Licence MIT](https://img.shields.io/badge/licence-MIT-1E6FA8?style=flat-square)](https://github.com/sofia2027/riverwhy/blob/main/LICENSE)
[![Open in Colab](https://img.shields.io/badge/Open%20in-Colab-F9AB00?style=flat-square&logo=googlecolab&logoColor=white)](https://colab.research.google.com/github/sofia2027/riverwhy/blob/main/notebooks/riverwhy.ipynb)

</div>

![Map of the land above the Yamuna at Delhi, with its rivers and 57 wastewater plants. Next to it a chart: the less river water for each person, the more stations are among the dirtiest.](https://raw.githubusercontent.com/sofia2027/riverwhy/main/docs/media/example.png)

The Yamuna at Delhi is one of the dirtiest of 24,751 measured places on rivers. Why? 42 million people live on the
land above it. The wastewater plants there serve only 14.7 million of them. And for so many people the river is small:
on an average day it has 630 litres of water for each one.

Choose a place on a river, and riverwhy tells you

- **what is above it:** the wastewater plants, the people and the land, side rivers included
- **how much of the river is wastewater,** on an average day, or on a day that you choose
- **whether that explains the dirt:** how dirty are other rivers with as little water for each person?
- **where it gets worse:** between which two measured places, and if the plants there can be the reason

For this it brings four open data sets together: the wastewater plants of
[HydroWASTE](https://doi.org/10.5194/essd-14-559-2022), 3.1 million water samples from
[GRQA](https://doi.org/10.5194/essd-13-5483-2021), the people of the
[Global Human Settlement Layer](https://human-settlement.emergency.copernicus.eu/) and the rivers of
[HydroRIVERS](https://www.hydrosheds.org/products/hydrorivers).
[gaugelink](https://github.com/sofia2027/gaugelink) finds out what lies above what.

It is made for

- **engineers** who need to know what is above a water intake, and how much wastewater the river carries on a dry day
- **decision makers** who can improve only a few plants, and ask which ones to look at first
- **researchers** who need these numbers for hundreds of places in one table

**A plant on the list is a place to start looking, and no proof.** riverwhy looks at people and their wastewater.
Fields, farm animals, industry and mines aren't in it. And the list of plants has gaps, above all in Africa and Asia.

**Never used Python? [Open the notebook in Google Colab](https://colab.research.google.com/github/sofia2027/riverwhy/blob/main/notebooks/riverwhy.ipynb)** and click ▶ on
each box, from top to bottom. It shows the Yamuna and all of South Africa, and then does the same for a country and a
place that you choose. A Google account is all you need.

## Try it

```
pip install riverwhy
```

```python
import riverwhy as rw

place = rw.why("GEMSTAT:IND00611")   # the Yamuna at Okhla in Delhi
print(place)
```

```
Yamuna at Okhla After Meeting of Shahdara Drain Delhi, India
station GEMSTAT:IND00611, at 28.5333, 77.3307

How dirty is it?
  ammonium   18 mg/l     one of the dirtiest of all stations   11 samples, 2020
  oxygen     1.5 mg/l    dirtier than 99 of 100 stations       19 samples, 2018 to 2020
  nitrate    1.5 mg/l    dirtier than 72 of 100 stations       11 samples, 2020

What is above it?
  37,200 km² of land, where 42,000,000 people live.
  57 wastewater plants for 14,700,000 people. On an average day 10 of every 100 litres in the river come out of them.
  The largest is Okhla Phase III: 1,350,000 people, 4.1 km up the river.
  27,400,000 people above aren't on a listed plant.
  For each person who lives above, the river has 630 litres of water on an average day.

Where does it get worse?
  Between Delhi Railway Bridge (18 km up) and Yamuna at Nizamuddin Delhi (9.9 km up), ammonium rose from 5.3 to 13 mg/l (2020), 2.4 times as much.
  In between, side rivers included: 3 plants, the largest is Dr Sen Nursing Home Nalla (66,100 people, 9.9 km up). 1,400,000 people live there.
  To cause this, their water would have to hold 8,180 mg/l of ammonium. Even raw wastewater holds only 20 to 75, so something else adds to it.
  To see that place: riverwhy.why("GEMSTAT:IND00257")

Why?
  People and their wastewater are the likely reason.
  Of 100 stations with about as much water for each person, 38 are among the dirtiest tenth for ammonium. Normal is 10.
  More than half of the people above aren't on a listed plant.

Note: The average day has the natural flow of 1971 to 2000, before water is taken out for fields and towns. In dry months the plants' part is larger.

Not looked at: fields, farm animals, industry and mines.
```

`GEMSTAT:IND00611` is the id of this station in the archive. `rw.stations("Yamuna")` shows the ids of all stations with
this name.

**Any other place works too.** Give its latitude and longitude. If you know how much water the river carried on a day,
in m³/s, give that as well:

```python
place = rw.why((-33.794, 25.456), flow=0.34)   # the Swartkops in South Africa
print(place)
```

```
-33.794, 25.456
…
What is above it?
  1,110 km² of land, where 271,000 people live.
  2 wastewater plants for 181,000 people. On an average day 12 of every 100 litres in the river come out of them.
  The largest is Kelvin Jones: 178,000 people, 3.5 km up the river.
  90,200 people above aren't on a listed plant.
  For each person who lives above, the river has 790 litres of water on an average day.
  On the day with 0.34 m³/s it was 87 of every 100 litres.
…
```

That day was 17 March 2023. The [gauge above the plant](https://www.dws.gov.za/Hydrology/Verified/HyData.aspx?Station=M1H012100.00&DataType=Daily&StartDT=2023-03-01&EndDT=2023-03-31&SiteType=RIV)
measured only 0.06 m³/s, and the plant adds about 0.28. The plants put out about the same water every day. The river
doesn't: 12 of 100 litres on an average day were 87 on this one.

With the flow, an amount in a litre becomes an amount per day. In the Swartkops,
[researchers counted](https://doi.org/10.1038/s41598-025-29279-6) 9 small pieces of plastic in a litre, on average. If there are as many
on both days, this many flow past:

```python
print(f"{place.per_day(9) / 1e6:,.0f} million pieces on an average day")
print(f"{place.per_day(9, flow=0.34) / 1e6:,.0f} million on that dry day")
```

```
1,940 million pieces on an average day
264 million on that dry day
```

## Which plants should we look at first?

```python
worse = rw.worse("South Africa")
worse[["largest_plant", "above", "below", "times", "share_added", "years", "sure"]].head()
```

```
                                largest_plant   above  below  times  share_added         years  sure
0                               Baviaanspoort  0.0795  2.950   37.1         69.1  2004 to 2007  high
1                              Modimolle WWTW  0.0410  1.216   29.7         27.8  2005 to 2006  high
2  Mossel Bay Hartenbos Regional at Hartenbos  0.0200  0.530   26.5         48.9  2000 to 2007  high
3                      Rooiwal Northern Works  0.2000  5.000   25.0         81.2  2005 to 2007  high
4                               Ladysmith STW  0.0200  0.445   22.3          5.2  2005 to 2007  high
```

Each row is a stretch of river with a measured place at its upper and its lower end, and at least one plant in between.
Below Baviaanspoort, the river had 37 times as much ammonium as above it: 2.95 mg in a litre, and not 0.08. There, 69 of every 100 litres
come out of plants. Look at the years, too: the plant can be better today, or worse.

**The water gets worse, and no listed plant explains it?** `rw.worse("South Africa", by_plants=False)` shows these places. There are
32 of them in South Africa, and 52 in India. Even raw wastewater from the listed plants
couldn't make the water so dirty. So a plant is missing on the list, or its numbers are too low, or the dirt comes from something else.

## What you can ask

| you want | you type |
|---|---|
| a measured station | `rw.why("GEMSTAT:IND00611")` |
| any other place: latitude, longitude | `rw.why((-33.794, 25.456))` |
| the same on a day with this flow, in m³/s | `rw.why((-33.794, 25.456), flow=0.34)` |
| the same on a date, if you don't know the flow | `rw.why("GLORICH:102304", date="2023-08-15")` |
| the same with your own samples, in mg/l | `rw.why((-33.794, 25.456), measured={"ammonium": 0.4})` |
| the plants to look at first | `rw.worse("Italy", "phosphorus")` |
| the same around a place | `rw.worse(near=(45.46, 9.19), within=100)` |
| places that get worse, and no listed plant explains it | `rw.worse("India", by_plants=False)` |
| all this for a table of places | `rw.add(table)` |
| to look for a station | `rw.stations("Yamuna")`, `rw.stations(country="Poland")` |
| to look for a plant | `rw.plants("Okhla")`, `rw.plants(near=(52.2, 21.0))` |
| to know what to cite | `print(rw.citation())` |

For a date, [regauge](https://github.com/sofia2027/regauge) estimates the flow from the river gauges nearby. It needs
Python 3.13 or newer, and `pip install regauge`.

`worse` takes ammonium, phosphorus, BOD, nitrate or oxygen. BOD tells how much oxygen the dirt in the water uses up in five days.

If your point is next to a small stream and a large river, riverwhy takes the one that fits best, says how sure that is, and
gives you a point on the other one.

## What you get

`print` shows the answer in words. The rest is in here:

| | |
|---|---|
| `place.plants` | the plants above, the nearest first: name, people served, water per day, how it cleans, km up the river |
| `place.people` | the people who live above |
| `place.without_plant` | those of them who aren't on a listed plant |
| `place.share` | of 100 litres in the river, how many come out of plants on an average day |
| `place.share_on(flow)` | the same for a flow in m³/s, or for a pandas Series with the flow of many days |
| `place.litres_per_person` | the river water for each person above, in litres per day |
| `place.water` | what was measured here, and how many of 100 stations are cleaner |
| `place.stations` | the measured stations up and down the same river |
| `place.reason` | `people`, `partly people`, `not people`, `nitrate`, `clean` or `not measured` |
| `place.per_day(9)` | how much flows past on an average day if a litre has 9 of it. `per_day(9, flow=0.34)` takes the flow of a day |
| `place.notes` | what to be careful with |
| `place.to_csv("plants.csv")` | saves the plants as a file that Excel opens |

`worse` gives a normal pandas table. These are its main columns:

| column | meaning |
|---|---|
| `name_above`, `name_below` | the two measured stations. `station_above` and `station_below` are their ids |
| `above`, `below`, `times` | the middle value at each of them in mg/l, and how many times worse the lower one is |
| `dirtier_than` | of 100 stations in the world, how many are cleaner than the lower one |
| `years`, `same_years` | when it was measured. If the two have no year in common, only a larger step counts |
| `plants`, `people` | how many plants are in between, and how many people live there, side rivers included |
| `largest_plant`, `km_to_plant` | the largest of them, and how far it is up the river from the lower station. 0 means right next to it |
| `share_added` | of 100 litres at the lower station, how many come out of these plants on an average day |
| `needed` | what the plants' water would have to hold to cause this, in mg/l. Raw wastewater has up to 75 of ammonium |
| `sure` | how sure it is that the plants are the reason: `high`, `middle` or `low` |

`add` gives your own table back, with these columns added:

| column | meaning |
|---|---|
| `sure`, `why_sure` | how sure it is that this is the river of the place, and how it was found, or why there is none |
| `km_to_river` | how far away that river is |
| `land_km2`, `flow_m3s` | the land above, and the river's average flow without the plants' water |
| `people`, `litres_per_person` | the people who live above, and the river water for each of them per day |
| `plants`, `people_served` | the plants above, and the people on them |
| `share` | of 100 litres in the river, how many come out of plants on an average day |

## How good is it?

**Rivers with little water for each person above are the dirty ones.** Of 100 stations in each row, this many are among the dirtiest
tenth of the world. If the people above made no difference, it would be 10 everywhere.

| litres of river water for each person above, per day | ammonium | phosphorus | BOD | oxygen | nitrate |
|---|---|---|---|---|---|
| below 1,000 | 38 | 55 | 46 | 38 | 11 |
| 1,000 to 3,000 | 23 | 26 | 23 | 16 | 19 |
| 3,000 to 10,000 | 15 | 10 | 14 | 9 | 11 |
| 10,000 to 30,000 | 7 | 5 | 6 | 7 | 11 |
| 30,000 to 100,000 | 3 | 3 | 4 | 7 | 11 |
| above 100,000 | 2 | 3 | 3 | 5 | 3 |

This was counted at 17,347 stations in 41 countries. For nitrate, people explain little. Most of it comes from fields.

**The plants in `worse` are often the reason, but not always.** Rivers also get worse where there is no plant. I
counted how often, and took that away. What is left is due to the plants. Of 100 steps in the list, it's this many:

| `sure` | of 100 litres in the river, the plants add | ammonium | phosphorus |
|---|---|---|---|
| `high` | 5 or more | 73 | 73 |
| `middle` | 1 to 5 | 50 | 60 |
| `low` | less than 1 | 35 | 52 |

For BOD, nitrate and oxygen the plants explain less, so there the same water gives one grade lower. A `low` for these three is
hardly better than chance.

**It can't explain every dirty river.** Of the 1,222 stations among the dirtiest tenth for ammonium, 448 have no
listed plant above, which is 37 of 100. The middle one of these has 52,000 people above. Either a plant is missing on the list, or
the people have none, or the dirt comes from something else.

**The average flow is a model, and no measurement.** Its makers compared it with
[3,003 river gauges](https://data.hydrosheds.org/file/technical-documentation/HydroRIVERS_TechDoc_v10.pdf). On average it is 35% off, and
13% for rivers with 100 m³/s or more. Where much water is taken out for fields, it is off by more.

[How this was measured, and how to repeat it](https://github.com/sofia2027/riverwhy/tree/main/benchmarks)

## How it works

1. **The river.** A measured station already has its river. Any other place is put on the river map by
   [gaugelink](https://github.com/sofia2027/gaugelink).
2. **What is above.** All plants, and all people of the world in squares of 1 km, were put on their nearest river once, and come with
   the library. gaugelink gives each piece of river a number. With these numbers, riverwhy knows at once what is above a place.
3. **The share of wastewater.** The water of all plants above, divided by the average flow of the river with this
   water in it. If you give the flow of a day, it's divided by that flow.
4. **How dirty?** The middle value of all samples since 2000 is compared with all other stations.
5. **Is it the people?** riverwhy looks at the stations with about as much river water for each person above. If 20 or more
   of 100 are among the dirtiest tenth, people are the likely reason. Normal is 10.
6. **Where does it get worse?** Each station is compared with the next one up the same river, in the same years. A step counts if it is larger than nine
   of ten steps without a plant in between. Then comes a simple sum: how much would the plants' water have to hold to cause this
   step? If it is more than raw wastewater holds, the plants alone can't be the reason.

## Where there are measurements

| | stations | samples of |
|---|---|---|
| United States | 5,624 | 2000 to 2020 |
| Poland | 3,410 | 2013 to 2022 |
| France | 2,637 | 2000 to 2022 |
| Italy | 2,595 | 2012 to 2022 |
| India | 1,988 | 2000 to 2021 |
| Mexico | 1,834 | 2012 to 2021 |
| South Africa | 923 | 2000 to 2008 |
| Canada | 847 | 2000 to 2019 |
| Germany | 802 | 2000 to 2022 |
| Australia | 485 | 2000 to 2011 |

31 more countries have fewer: Argentina, Austria, Belgium, Brazil, Bulgaria, Cameroon, China, Congo, Croatia, Cyprus, Estonia,
Finland, Greece, Iceland, Ireland, Kosovo, Latvia, Lithuania, Montenegro, the Netherlands, North Macedonia, Norway, Portugal, Russia,
Serbia, Slovakia, Slovenia, Spain, Sweden, Switzerland and Uruguay.

Everywhere else, riverwhy tells what is above a place, but not how dirty it is. If you have samples of your own, give them with `measured=`.

## Where it goes wrong

- **Plants are missing.** The list has 964 plants in South Africa and 132 in Egypt, but 3 in Nigeria. So
  "no listed plant" doesn't mean that there is none.
- **Numbers of plants are partly estimates.** For many plants, HydroWASTE had to estimate the people or the water. The column
  `estimated` says which. Nobody lists where the pipe of each plant ends, so riverwhy takes the nearest river within 5 km. Next to
  two rivers, that can be the wrong one. A plant that the map puts up to 250 m below your place counts as above it,
  because the samples show that this is often so.
- **`share` counts water, not dirt.** A good plant gives clean water. And a river cleans itself on the way, so a plant 200 km up matters
  less than one 2 km up, but its water counts the same.
- **The average day is a natural one,** of 1971 to 2000, before water is taken out for fields and towns. In a dry country the
  river often has far less. If you know the flow, give it.
- **Old samples.** At one station in four, the last sample is from before 2010. Look at the years.
- **Small streams.** Below 100 km² of land, the number of people is rough. Canals and pipes from another valley aren't on the map.
- **Other reasons.** Fields, farm animals, industry and mines aren't looked at.

## What it loads

The tables come with the library, 12 MB in all. So stations, plants and `worse` work without internet, and an answer takes
a second or two. For a place that isn't a measured station, riverwhy needs the river map of its part of the world. The first time, that loads 9 to 108 MB,
and it stays on your disk. Each new place then takes 10 to 30 seconds. `add` reads the map only once for a whole table.
You need no account and no key.

## Credits

- **Wastewater plants:** HydroWASTE by Heloisa Ehalt Macedo and others,
  [doi:10.5194/essd-14-559-2022](https://doi.org/10.5194/essd-14-559-2022), CC BY 4.0.
- **Water samples:** GRQA 1.4 by Holger Virro and others,
  [doi:10.5194/essd-13-5483-2021](https://doi.org/10.5194/essd-13-5483-2021), CC BY 4.0. It collects the samples of many
  agencies.
- **People:** the population map GHS-POP R2023A by Marcello Schiavina, Sergio Freire and Kytt MacManus, from the Joint Research
  Centre of the European Commission,
  [doi:10.2905/2FF68A52-5B5B-4A22-8F40-C41DA8332CFE](https://doi.org/10.2905/2FF68A52-5B5B-4A22-8F40-C41DA8332CFE), CC BY 4.0.
- **Rivers and their average flow:** HydroRIVERS by Bernhard Lehner and Günther Grill,
  [doi:10.1002/hyp.9740](https://doi.org/10.1002/hyp.9740).
- **What raw wastewater holds:** Henze and Comeau (2008), Wastewater Characterization, in *Biological Wastewater Treatment*, IWA Publishing.
- **Related work:** [HydroFATE](https://doi.org/10.5194/gmd-17-2877-2024) and
  [ePiE](https://pmc.ncbi.nlm.nih.gov/articles/PMC6328286) go the other way. They start with what people use at home, such as
  medicine, and work out how much of it should be in a river.

This product riverwhy incorporates data from the HydroSHEDS version 1 database which is © World Wildlife Fund, Inc. (2006-2022) and has been
used herein under license. WWF has not evaluated the data as altered and incorporated within riverwhy, and therefore gives no warranty
regarding its accuracy, completeness, currency or suitability for any particular purpose. Portions of the HydroSHEDS v1 database
incorporate data which are the intellectual property rights of © USGS (2006-2008), NASA (2000-2005), ESRI (1992-1998), CIAT
(2004-2006), UNEP-WCMC (1993), WWF (2004), Commonwealth of Australia (2007), and Her Royal Majesty and the British Crown and are used
under license. The HydroSHEDS v1 database and more information are available at https://www.hydrosheds.org.

The code is MIT licensed. The tables keep the
[terms of their sources](https://github.com/sofia2027/riverwhy/blob/main/src/riverwhy/data/LICENSES.md). This is an unofficial package, not
affiliated with any of them.

## Development

```
pip install -e ".[test]"
pytest               # offline
pytest -m network    # loads the real river maps, 0.5 GB
```

[How the tables are made](https://github.com/sofia2027/riverwhy/tree/main/tools)

# Does it explain dirty rivers?

Measured on 29 December 2026 with riverwhy 0.1.0.

riverwhy says two things about a river. People above are the likely reason for its dirt. And these plants are a likely reason why
it gets worse here. Both were tested with all stations of the archive.

"Dirty" always means the same here: among the dirtiest tenth of all stations. So 10 of 100 stations are dirty, whatever the reason.
The value of a station is the middle one of all its samples since 2000. "Sure" stations are those that gaugelink puts on
their river with the grade high or middle. Only they are counted, and every place only once.

Repeat all of it: `python benchmarks/what_explains.py`. It needs only the library, and takes about half a minute.

## 1. Are rivers with many people and little water dirty?

For each of 17,347 stations in 41 countries, the average flow of the river was divided by the people who live above. Of
100 stations in each row, this many are dirty:

| litres of river water for each person above, per day | ammonium | phosphorus | BOD | oxygen | nitrate |
|---|---|---|---|---|---|
| below 1,000 | 38 | 55 | 46 | 38 | 11 |
| 1,000 to 3,000 | 23 | 26 | 23 | 16 | 19 |
| 3,000 to 10,000 | 15 | 10 | 14 | 9 | 11 |
| 10,000 to 30,000 | 7 | 5 | 6 | 7 | 11 |
| 30,000 to 100,000 | 3 | 3 | 4 | 7 | 11 |
| above 100,000 | 2 | 3 | 3 | 5 | 3 |

So yes, for ammonium, phosphorus, BOD and oxygen. (For oxygen, dirty means that there is little of it.) For nitrate, people
explain little.

**Is the water of the plants a better measure?** No. The rank correlation says how well the order of the stations agrees with the
order of the measured values. 1 is a perfect agreement, and 0 is none:

| | ammonium | phosphorus | BOD | nitrate | oxygen |
|---|---|---|---|---|---|
| litres of river water for each person | 0.50 | 0.54 | 0.46 | 0.27 | 0.26 |
| share of plant water in the river | 0.22 | 0.35 | 0.19 | 0.26 | -0.01 |
| stations | 11,035 | 12,830 | 4,884 | 12,326 | 12,172 |

That makes sense. A plant takes dirt out of the water, and people without a plant don't. So riverwhy uses the people for "Why?", and
shows the share of plant water next to it.

**Does it hold in every country?** Not equally. These are the countries with 60 stations or more for ammonium. The last column is
empty if there are fewer than 20 stations to count:

| | stations | rank correlation | stations with less than 10,000 litres for each person | of 100 of them, dirty |
|---|---|---|---|---|
| Austria | 87 | 0.79 | 30 | 0 |
| Australia | 65 | 0.75 | 9 |  |
| Sweden | 117 | 0.57 | 8 |  |
| Bulgaria | 67 | 0.54 | 26 | 27 |
| Italy | 1,181 | 0.52 | 450 | 20 |
| France | 1,958 | 0.49 | 328 | 12 |
| Greece | 171 | 0.48 | 39 | 21 |
| Ireland | 140 | 0.44 | 4 |  |
| South Africa | 911 | 0.41 | 580 | 20 |
| Norway | 125 | 0.39 | 10 |  |
| Germany | 621 | 0.34 | 514 | 14 |
| Uruguay | 87 | 0.34 | 1 |  |
| Switzerland | 104 | 0.32 | 31 | 0 |
| Poland | 1,937 | 0.30 | 1,157 | 14 |
| United States | 1,602 | 0.29 | 548 | 7 |
| India | 890 | 0.23 | 655 | 50 |
| Lithuania | 272 | 0.16 | 14 |  |
| Estonia | 100 | 0.11 | 5 |  |
| Netherlands | 96 | 0.10 | 78 | 19 |

With as little water for each person, half of the stations in India are dirty, and none in Austria or Switzerland. The list of
plants shows a reason. In Austria and Switzerland, most people on a plant have one of the best kind (advanced). In India, almost nobody has.
riverwhy compares a place with the whole world, and not with its own country.

## 2. Does the water get worse below plants?

Each station was compared with the next one up the same river, with the samples of the years that both have. That gives 18,103
comparisons. 1,871 more have no year in common. riverwhy marks those.

Water also gets worse where there is no plant. In one of ten comparisons without a plant, it rises by more than this:

| | ammonium | phosphorus | BOD | nitrate | oxygen |
|---|---|---|---|---|---|
| in the same years | 2.23 times | 1.84 | 1.56 | 2.06 | 1.17 |
| in different years | 3.74 times | 1.83 | 1.47 | 3.65 | 1.26 |

riverwhy calls only a larger step "clearly worse". Now the stretches with plants. Of 100 comparisons, this many have such a step:

| the plants in between add | ammonium | phosphorus | BOD | nitrate | oxygen |
|---|---|---|---|---|---|
| no plant | 10 | 10 | 10 | 10 | 10 |
| less than 1 of 100 litres | 12 | 13 | 8 | 10 | 9 |
| 1 to 5 | 20 | 21 | 9 | 12 | 10 |
| more than 5 | 33 | 36 | 23 | 18 | 20 |

The more water the plants add, the more often the river gets clearly worse. Under 5 of 100 litres, this can't be seen for BOD, nitrate and
oxygen. That's why they get one grade less in the column `sure`.

## 3. How often are the plants really the reason?

A step is on the list of `worse()` if the plants could explain it: their water wouldn't have to hold more than raw wastewater does. Some
of these steps would be there without the plants. To count them, each stretch without a plant got the plant water of another
stretch at random, 200 times, and went through the same rule. What is above this number is due to the plants.

| | `sure` | stretches with plants | on the list | by chance | due to the plants, of 100 on the list | likely between |
|---|---|---|---|---|---|---|
| ammonium | high | 132 | 44 | 13 | 71 | 63 and 76 |
| | middle | 379 | 68 | 34 | 50 | 39 and 58 |
| | low | 1,378 | 95 | 59 | 38 | 26 and 47 |
| phosphorus | high | 135 | 48 | 13 | 73 | 67 and 78 |
| | middle | 413 | 79 | 33 | 58 | 50 and 64 |
| | low | 1,781 | 103 | 51 | 51 | 41 and 57 |
| BOD | middle | 31 | 7 | 3 | 57 | 0 and 73 |
| | low | 994 | 44 | 51 | 0 | 0 and 8 |

So a plant with the grade high is the reason in about 7 of 10 cases, and one with the grade low in about 4 to 5 of 10. For BOD, there are too few
stretches with much plant water to be sure, and the grade low says nothing.

This only says that the plants are the reason, and not which one of them. If there are several in between, look at all of them:
`rw.why(station_below).plants` lists them.

## 4. What stays without an explanation?

Of the 1,222 stations that are dirty for ammonium, 464 have no listed plant above. That is 38 of 100. The middle one of them has 46,000
people above. 212 are in India, 80 in Poland, 54 in South Africa, 39 in the United States, 31 in Italy and 14 in France.

There can be a plant that isn't on the list, or people without one, or something else than people. The data can't tell which.

## What was not tested

- **Which plant pollutes.** For that, someone has to take a sample at its pipe.
- **The flow.** It comes from the makers of HydroRIVERS, who
  [compared it with 3,003 river gauges](https://data.hydrosheds.org/file/technical-documentation/HydroRIVERS_TechDoc_v10.pdf): on average
  35% off, and 13% for rivers with 100 m³/s or more.
- **Countries without stations.** Most of Africa and Asia has none in the archive. There, only the comparison with other countries is left.

# Changelog

## 0.1.0

First release.

- `why()` tells what lies above a place on a river: the wastewater plants, the people and the average flow. It says whether that
  explains what was measured there, and where on the river the water gets worse.
- `worse()` lists the places where the water gets clearly worse below wastewater plants, for a country or around a place. With
  `by_plants=False` it lists those that no listed plant explains.
- `add()` tells what lies above each place of a table.
- `stations()` and `plants()` show what is in the two lists: 24,751 measured stations in 41 countries, and 58,502 wastewater plants.
- `share_on()` and `per_day()` take the flow of a day: how much of the river is wastewater then, and how much of something flows past.

What changed in each version, newest first. [How versions are numbered](https://github.com/kitmacleod/uk-ireland-rainfall-benchmark/blob/main/CONTRIBUTING.md#versions).

## 0.2.0 (2 January 2027)

Ireland, radar, ERA5, longer records and a redesigned website.

### Added

- The results are now on the front page: choose a question, and see the map, charts and a short answer together. Each view has its own address, so it can be shared.
- Ireland, with the Met Office radar and ERA5 compared across both islands from October 2006 to September 2016. Radar faults are found and left out.
- ERA5 compared with the other products, by day and by hour.
- Days sorted into mostly frontal and mostly convective rain with ERA5, and checked against Lamb weather types.
- Comparison of HadUK-Grid and CEH-GEAR on squares of 5, 10, 25 and 50 km, by decade from 1961 to 2016, with Northern Ireland and with the wettest day and five days of each year.
- Decision to cover both islands on a 10 km grid ([record 0012](https://github.com/kitmacleod/uk-ireland-rainfall-benchmark/blob/main/docs/adr/0012-ireland.md)).
- Page of questions, with a way to suggest your own.
- Credits for the rainfall tools by Tom Keel at UKCEH.
- Visits are counted with GoatCounter, without cookies.

### Changed

- Navigation is on the left of every page, and the design matches Water futures.
- The project is now called uk-ireland-rainfall-benchmark, and the website has moved to match.
- Scores for each catchment are now one file for each pair of products, in `results/by-catchment/`.

## 0.1.0 (1 January 2027)

The first comparison: four rainfall products against each other.

### Added

- Download and checking of the four rainfall products in CAMELS-GB v2, for 671 catchments from October 2006 to September 2016.
- Tests of time labels. Hours in CAMELS-GB v2 are labelled by their end, so a rain day starts with the hour labelled 10:00.
- Comparison by season, region, catchment area, height and type of day, with results as CSV files.
- Website with an interactive map, datasets, methods and this changelog.
- Eleven decision records.

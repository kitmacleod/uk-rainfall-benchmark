What changed in each version, newest first. [How versions are numbered](https://github.com/kitmacleod/uk-ireland-rainfall-benchmark/blob/main/CONTRIBUTING.md#versions).

## 0.2.0 (in progress)

Ireland, longer records and a redesigned website.

### Added

- The results are now on the front page: choose a question, and see the map, charts and a short answer together. Each view has its own address, so it can be shared.
- Comparison of HadUK-Grid and CEH-GEAR on squares of 5, 10, 25 and 50 km, by decade from 1961 to 2016, with Northern Ireland and with the wettest day and five days of each year.
- Ireland and a 10 km grid are now in scope ([record 0012](https://github.com/kitmacleod/uk-ireland-rainfall-benchmark/blob/main/docs/adr/0012-ireland.md)).
- Page of questions, with a way to suggest your own.
- Credits for the rainfall tools by Tom Keel at UKCEH.
- Visits are counted with GoatCounter, without cookies.

### Changed

- Navigation is on the left of every page, and the design matches Water futures.
- The project is now called uk-ireland-rainfall-benchmark, and the website has moved to match.
- Scores for each catchment are now one file for each pair of products, in `results/by-catchment/`.

### Still to come in this version

- Ireland on the 10 km squares, starting with ERA5.
- ERA5 and ERA5-Land compared with the other products.

## 0.1.0 (1 January 2027)

The first comparison: four rainfall products against each other.

### Added

- Download and checking of the four rainfall products in CAMELS-GB v2, for 671 catchments from October 2006 to September 2016.
- Tests of time labels. Hours in CAMELS-GB v2 are labelled by their end, so a rain day starts with the hour labelled 10:00.
- Comparison by season, region, catchment area, height and type of day, with results as CSV files.
- Website with an interactive map, datasets, methods and this changelog.
- Eleven decision records.

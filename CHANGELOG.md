What changed in each version, newest first. [How versions are numbered](https://github.com/kitmacleod/uk-ireland-rainfall-benchmark/blob/main/CONTRIBUTING.md#versions).

## Not yet released

### Added

- Ireland and a 10 km grid are now in scope ([record 0012](https://github.com/kitmacleod/uk-ireland-rainfall-benchmark/blob/main/docs/adr/0012-ireland.md)).
- Page of questions, with a way to suggest your own.
- Credits for the rainfall tools by Tom Keel at UKCEH.

### Changed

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

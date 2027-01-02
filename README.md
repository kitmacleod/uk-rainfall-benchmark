# UK and Ireland rainfall benchmark

Which rainfall data should you use for which question? This project compares gauge, radar, weather-model and satellite rainfall for the UK and Ireland, and will recommend products for each use, season, scale and type of rain.

**Website:** <https://kitmacleod.github.io/uk-ireland-rainfall-benchmark/>

**Status:** version 0.2.0 compares six products with each other. It covers 671 catchments in Great Britain, and squares of 5 to 50 km across the UK and Ireland, from October 2006 to September 2016. Two gauge products go back to 1961. It shows where they disagree. It does not yet say which is right, because that needs gauges that the products did not use.

- [Questions](questions.qmd), and how to [suggest your own](https://github.com/kitmacleod/uk-ireland-rainfall-benchmark/issues/new?template=question.yml)
- Results for [rain in catchments](results.qmd), also as [CSV files](results/)
- Results for [years and scale](grid.qmd): two gauge products by decade, in squares of 5 to 50 km
- Results for [radar, ERA5 and Ireland](islands.qmd)
- [Datasets](datasets.qmd): what is tested now and what comes next
- [Methods](methods.qmd)
- [Decision records](docs/adr/index.md): why it is done this way
- [Changelog](CHANGELOG.md)
- [How to contribute](CONTRIBUTING.md)

## Run it

You need [uv](https://docs.astral.sh/uv/) and about 3 GB of disk. The first download reads 11 GB and keeps only the part it needs.

```
uv sync
uv run python -m ukrain.camels data        # download and cut, about 15 minutes
uv run python -m ukrain.era5 data          # ERA5, which can wait hours in a queue
uv run python -m ukrain.agreement data results
uv run python -m ukrain.grid data 1961 2015   # squares: reads about 15 GB and keeps 1.5 GB, about 20 minutes
uv run python -m ukrain.radar data 2006 2015   # radar: reads about 150 GB and keeps 4 GB, about 3 hours
uv run python -m ukrain.grid_scores data results   # about 15 minutes
uv run python -m ukrain.tables             # rebuild the tables on the results page
uv run pytest
```

ERA5 needs a free [Copernicus account](https://cds.climate.copernicus.eu). Accept the licence on each dataset's page, and put your key in the environment variable `CDSAPI_KEY`.

To preview the website, install [Quarto](https://quarto.org) 1.11.10 and run `quarto preview`. A push to `main` publishes the site.

## Thanks

This project builds on the work of Tom Keel at the UK Centre for Ecology & Hydrology: [RainfallQC](https://github.com/Thomasjkeel/RainfallQC), [RainfallGridder](https://github.com/Thomasjkeel/RainfallGridder) and [notebooks for rain radar](https://github.com/Thomasjkeel/access-FDRI-catchment-rain-radar). [How they are used](docs/adr/0011-build-on-ukceh-tools.md).

## Licence

The code is under the [MIT licence](LICENSE). Data keep the licences of their sources, which are listed under [Datasets](datasets.qmd#credits). The [map and chart libraries](assets/vendor/) are under the ISC licence.

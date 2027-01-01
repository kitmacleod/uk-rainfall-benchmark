# UK rainfall benchmark

Which rainfall data should you use for which question? This project compares gauge, radar, weather-model and satellite rainfall for Great Britain, and will recommend products for each use, season, scale and type of rain.

**Website:** <https://kitmacleod.github.io/uk-rainfall-benchmark/>

**Status:** version 0.1.0 compares four products with each other, for 671 catchments from October 2006 to September 2016. It shows where they disagree. It does not yet say which is right, because that needs gauges that the products did not use.

- [Results](results.qmd), also as [CSV files](results/)
- [Datasets](datasets.qmd): what is tested now and what comes next
- [Methods](methods.qmd)
- [Decision records](docs/adr/index.md): why it is done this way
- [Changelog](CHANGELOG.md)
- [How to contribute](CONTRIBUTING.md)

## Run it

You need [uv](https://docs.astral.sh/uv/) and about 1 GB of disk. The first command reads 11 GB and keeps only the part it needs.

```
uv sync
uv run python -m ukrain.camels data        # download and cut, about 15 minutes
uv run python -m ukrain.agreement data results
uv run python -m ukrain.tables             # rebuild the tables on the results page
uv run pytest
```

To preview the website, install [Quarto](https://quarto.org) 1.11.10 and run `quarto preview`. A push to `main` publishes the site.

## Licence

The code is under the [MIT licence](LICENSE). Data keep the licences of their sources, which are listed under [Datasets](datasets.qmd#credits). The [map and chart libraries](assets/vendor/) are under the ISC licence.

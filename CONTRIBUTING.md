# How to contribute

To say that a result does not match what you see, or to suggest a dataset, [open an issue](https://github.com/kitmacleod/uk-ireland-rainfall-benchmark/issues).

## Making a change

1. Work on a branch and open a pull request.
2. Update the documentation in the same change. If results change, rebuild the tables with `uv run python -m ukrain.tables`.
3. Add a line under "Not yet released" in [CHANGELOG.md](CHANGELOG.md).
4. Run `uv run pytest` and `uv run ruff check`.

A choice that affects the results gets a [decision record](docs/adr/index.md) with five parts: status, context, decision, alternatives not used, and consequences.

## Adding a rainfall product

1. Check its licence, and add it to [datasets.qmd](datasets.qmd) with its source, period, grid and the gauges it uses.
2. Write one module in `src/ukrain/` that fetches it and returns rain in mm per hour or day for each catchment, in UTC.
3. Test its time labels against a product already here, as `check_labels` in `src/ukrain/agreement.py` does.

Two rules always hold:

- **October 2016 to September 2022 is locked** until the final check ([record 0005](docs/adr/0005-periods.md)). Do not download, plot or score rain or flow from those years.
- **Do not commit rainfall data.** `data/` is ignored by Git ([record 0008](docs/adr/0008-publish-scores-not-rainfall.md)).

## Versions

Versions follow [semantic versioning](https://semver.org). A change to published results raises the middle number, and is explained in the changelog.

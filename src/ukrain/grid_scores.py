"""Compare daily rainfall products on squares: by decade, season, place and size of square.

This measures agreement, never which product is right (docs/adr/0003).

uv run python -m ukrain.grid_scores data results
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr
from pyproj import Transformer

from ukrain.grid import SIZE, X, Y
from ukrain.groups import SEASONS

# Water years run from October to September, and are named here by the year in which they start.
PERIODS = {f"{y}s": range(y + 1, y + 11) for y in (1960, 1970, 1980, 1990, 2000)}
PERIODS["2010s"] = range(2011, 2016)  # stops at September 2016, because later years are locked
PERIODS["Main period"] = range(2006, 2016)
PERIODS["All years"] = range(1961, 2016)
YEARS = {str(y): range(y, y + 1) for y in range(1961, 2016)}
BLOCKS = {5: 1, 10: 2, 25: 5, 50: 10}  # km across: number of 5 km squares across
MAIN_SIZE = 10
MIN_CELLS = 20  # of the 25 cells of 1 km in a square, so that coasts are compared fairly
MIN_FULL = 0.75  # share of a larger square that must have data
NORTHERN_IRELAND = "Northern Ireland"


def places(catchments):
    """The region of each 5 km square: Northern Ireland, or the region of the nearest river gauge."""
    to_grid = Transformer.from_crs("EPSG:4326", "EPSG:27700", always_xy=True)
    east, north = to_grid.transform(catchments.lon.to_numpy(), catchments.lat.to_numpy())
    xs, ys = (v.ravel() for v in np.meshgrid(X, Y))
    nearest = [
        np.argmin((east - x) ** 2 + (north - y) ** 2) for x, y in zip(xs, ys, strict=True)
    ]
    region = catchments.region.to_numpy()[nearest].astype(object)
    region[(xs < 190_000) & (ys > 430_000) & (ys < 605_000)] = NORTHERN_IRELAND
    # The Isle of Man has no catchments, and is too small to report.
    region[(xs > 205_000) & (xs < 255_000) & (ys > 455_000) & (ys < 510_000)] = None
    return region


def load_year(folder, start):
    """Both products for one water year on the squares, as (days, squares), and the days."""
    with (
        xr.open_dataset(folder / f"gear_{start}.nc") as gear,
        xr.open_dataset(folder / f"haduk_{start}.nc") as haduk,
    ):
        use = (gear.cells.values >= MIN_CELLS).ravel()
        days = pd.DatetimeIndex(gear.time.values)
        a = haduk.rain.values.reshape(len(days), -1)
        b = gear.rain.values.reshape(len(days), -1)
    gap = ~use | np.isnan(a) | np.isnan(b)
    return np.where(gap, np.nan, a), np.where(gap, np.nan, b), days


def to_blocks(rain, across):
    """Average squares into larger ones. A larger square needs most of its parts."""
    days = len(rain)
    ny, nx = len(Y) // across, len(X) // across
    cut = rain.reshape(days, len(Y), len(X))[:, : ny * across, : nx * across]
    parts = cut.reshape(days, ny, across, nx, across)
    count = np.isfinite(parts).sum(axis=(2, 4))
    total = np.nansum(parts, axis=(2, 4))
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(count >= MIN_FULL * across**2, total / count, np.nan).reshape(days, -1)


def sums(a, b):
    """What is needed to work out the scores later, so that years can be added together."""
    both = np.isfinite(a) & np.isfinite(b)
    x, y = (np.where(both, v, 0).astype("float64") for v in (a, b))
    return np.stack(
        [v.sum(axis=0) for v in (both, x, y, x * x, y * y, x * y, np.abs(x - y))]
    )


def scores(total):
    """Difference in total rain, correlation, and rain that does not match, from `sums`."""
    n, x, y, xx, yy, xy, gap = total
    with np.errstate(invalid="ignore", divide="ignore"):
        return {
            "total_diff_pct": 100 * (x / y - 1),
            "correlation": (xy - x * y / n) / np.sqrt((xx - x * x / n) * (yy - y * y / n)),
            "mismatch_pct": 100 * gap / (x + y),
        }


def wettest(rain, length):
    """The most rain in any `length` days in a row, and when it ended. Gaps give no answer."""
    run = np.cumsum(np.vstack([np.zeros((1, rain.shape[1])), rain.astype("float64")]), axis=0)
    run = run[length:] - run[:-length]
    when = np.where(np.isnan(run).any(axis=0), -1, np.nan_to_num(run).argmax(axis=0))
    return np.where(when < 0, np.nan, run.max(axis=0)), when


def storms(a, b):
    """The wettest day and wettest five days of a year in each product, and if the day is the same."""
    (day_a, when_a), (day_b, when_b) = wettest(a, 1), wettest(b, 1)
    same = np.where(when_a < 0, np.nan, when_a == when_b)
    return np.stack([day_a, day_b, wettest(a, 5)[0], wettest(b, 5)[0], same])


def storm_scores(years):
    """Scores from `storms` for several years, as (years, 5, squares)."""
    day_a, day_b, five_a, five_b, same = np.moveaxis(years, 1, 0)
    return {
        "wettest_day_diff_pct": 100 * (day_a.mean(axis=0) / day_b.mean(axis=0) - 1),
        "wettest_five_diff_pct": 100 * (five_a.mean(axis=0) / five_b.mean(axis=0) - 1),
        "same_wettest_day_pct": 100 * same.mean(axis=0),
    }


def summarise(values, region, **labels):
    """The middle square, and the middle 80% of squares, for each region and for all of them."""
    frame = pd.DataFrame(values).assign(region=region)
    frame = frame[frame.region.notna() & frame.total_diff_pct.notna()]
    both = pd.concat([frame, frame.assign(region="Everywhere")])
    long = both.melt("region", var_name="measure").dropna()
    out = long.groupby(["region", "measure"]).value.agg(
        squares="size",
        median="median",
        tenth=lambda v: v.quantile(0.1),
        ninetieth=lambda v: v.quantile(0.9),
    )
    return out.reset_index().assign(**labels)


def main(data, results):
    place = places(pd.read_csv(results / "catchments.csv"))
    years = range(1961, 2016)
    kept = {}  # size: year: (sums for each season, storms)
    for start in years:
        a, b, days = load_year(data / "grid", start)
        season = days.month.map(SEASONS).to_numpy()
        for size, across in BLOCKS.items():
            x, y = to_blocks(a, across), to_blocks(b, across)
            parts = {s: sums(x[season == s], y[season == s]) for s in set(SEASONS.values())}
            kept.setdefault(size, {})[start] = parts, storms(x, y)
    summary, squares = [], []
    for size, across in BLOCKS.items():
        ny, nx = len(Y) // across, len(X) // across
        row, col = (v.ravel() for v in np.mgrid[:ny, :nx])
        middle = (row * across + across // 2) * len(X) + col * across + across // 2
        region = place[middle]
        # Single years are kept for the main size only, and are not split by season.
        for period, starts in (PERIODS | (YEARS if size == MAIN_SIZE else {})).items():
            chosen = [kept[size][s] for s in starts]
            storm = storm_scores(np.stack([c[1] for c in chosen]))
            for season in ("All year", "Winter", "Spring", "Summer", "Autumn"):
                if period in YEARS and season != "All year":
                    continue
                wanted = set(SEASONS.values()) if season == "All year" else {season}
                values = scores(sum(c[0][s] for c in chosen for s in wanted))
                if season == "All year":
                    values |= storm
                    if size == MAIN_SIZE and period in PERIODS:
                        edge = across * SIZE
                        east = X[0] - SIZE // 2 + (col + 0.5) * edge
                        north = Y[0] - SIZE // 2 + (row + 0.5) * edge
                        squares.append(
                            pd.DataFrame({"x": east, "y": north, "region": region} | values)
                            .assign(period=period)
                            .dropna(subset=["region", "total_diff_pct"])
                        )
                summary.append(
                    summarise(values, region, size_km=size, period=period, season=season)
                )
    out = results / "grid"
    out.mkdir(exist_ok=True)
    order = ["size_km", "period", "season", "region", "measure"]
    table = pd.concat(summary)[[*order, "squares", "median", "tenth", "ninetieth"]].round(3)
    single = table.period.isin(list(YEARS))
    table[~single].to_csv(out / "haduk_grid-ceh_gear-summary.csv", index=False)
    table[single].drop(columns=["size_km", "season"]).rename(
        columns={"period": "water_year"}
    ).to_csv(out / "haduk_grid-ceh_gear-years.csv", index=False)
    squares = pd.concat(squares).astype({"x": int, "y": int})
    squares.round(1).assign(correlation=squares.correlation.round(3)).to_csv(out / "haduk_grid-ceh_gear-squares.csv", index=False)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))

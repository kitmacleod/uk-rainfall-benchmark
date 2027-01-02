"""Compare daily rainfall products on squares: by decade, season, place and size of square.

This measures agreement, never which product is right (docs/adr/0003).

uv run python -m ukrain.grid_scores data results
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import shapely
import xarray as xr
from pyproj import Transformer

from ukrain.grid import SIZE, X, Y, era5_on_squares, era5_rain, rain_days, water_year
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
MOST_IN_AN_HOUR = 92  # mm. The UK record at one gauge, so a 5 km square with more is a radar fault
MIN_FULL = 0.75  # share of a larger square that must have data
NORTHERN_IRELAND, IRELAND = "Northern Ireland", "Ireland"
ALL_SEASONS = ("All year", "Winter", "Spring", "Summer", "Autumn")
# Radar and ERA5 cover both islands. The gauge products stop at the Irish border.
LONG_PAIRS = [("haduk_grid", "ceh_gear")]  # from 1961
SHORT_PAIRS = [("radar", "haduk_grid"), ("era5", "haduk_grid"), ("radar", "era5")]  # the main period


def places(catchments, outlines=None):
    """The region of each 5 km square: Ireland, or Northern Ireland, or that of the nearest river gauge.

    `outlines` is the file of national outlines. With it, squares centred on the sea have no region.
    """
    to_grid = Transformer.from_crs("EPSG:4326", "EPSG:27700", always_xy=True)
    east, north = to_grid.transform(catchments.lon.to_numpy(), catchments.lat.to_numpy())
    xs, ys = (v.ravel() for v in np.meshgrid(X, Y))
    nearest = [
        np.argmin((east - x) ** 2 + (north - y) ** 2) for x, y in zip(xs, ys, strict=True)
    ]
    region = catchments.region.to_numpy()[nearest].astype(object)
    region[(xs < 190_000) & (ys > 430_000) & (ys < 605_000)] = NORTHERN_IRELAND
    if outlines is not None:  # only for products that cover Ireland
        points = shapely.points(xs, ys)
        land = np.zeros(len(xs), bool)
        for nation in json.loads(outlines.read_text())["features"]:
            inside = shapely.contains(shapely.geometry.shape(nation["geometry"]), points)
            land |= inside
            if nation["properties"]["name"] == IRELAND:
                region[inside] = IRELAND
        region[~land] = None
    # The Isle of Man has no catchments, and is too small to report.
    region[(xs > 205_000) & (xs < 255_000) & (ys > 455_000) & (ys < 510_000)] = None
    return region


def without_faults(rain, reach=20):
    """Leave out radar hours with an impossible amount, and everything within `reach` squares (100 km).

    A fault in one radar spreads, so its neighbours that hour cannot be trusted either.
    """
    rain = rain.reshape(len(rain), len(Y), len(X)).copy()
    for hour, row, col in np.argwhere(rain > MOST_IN_AN_HOUR):
        rain[hour, max(0, row - reach) : row + reach + 1, max(0, col - reach) : col + reach + 1] = np.nan
    return rain.reshape(len(rain), -1)


class Products:
    """Daily rain on the 5 km squares, as (days, squares), one water year at a time."""

    def __init__(self, folder):
        self.folder = folder
        self._era5 = None

    def _file(self, name, start):
        with xr.open_dataset(self.folder / "grid" / f"{name}_{start}.nc") as data:
            rain = data.rain.values
            cells = data.cells.values.ravel() if "cells" in data else None
            return rain.reshape(len(rain), -1), cells, pd.DatetimeIndex(data.time.values)

    def ceh_gear(self, start):
        rain, cells, _ = self._file("gear", start)
        return np.where(cells >= MIN_CELLS, rain, np.nan)

    def haduk_grid(self, start):
        return self._file("haduk", start)[0]

    def radar(self, start):
        rain, _, hours = self._file("radar", start)
        rain = without_faults(rain)
        if (self.folder / "grid" / f"radar_{start + 1}.nc").exists() and start + 1 < 2016:
            more, _, later = self._file("radar", start + 1)  # the last rain day ends in the next year
            rain, hours = np.concatenate([rain, more[:9]]), hours.append(later[:9])
        return rain_days(rain, hours, water_year(start))

    def era5(self, start):
        if self._era5 is None:
            self._era5 = era5_rain(self.folder / "raw")
        days = water_year(start)
        part = self._era5.sel(valid_time=slice(days[0], days[-1] + pd.Timedelta(hours=33)))
        return rain_days(era5_on_squares(part), pd.DatetimeIndex(part.valid_time.values), days)

    def pair(self, a, b, start):
        """Two products for one year, with a gap in both wherever either has one."""
        x, y = getattr(self, a)(start), getattr(self, b)(start)
        gap = np.isnan(x) | np.isnan(y)
        return np.where(gap, np.nan, x), np.where(gap, np.nan, y)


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
    """The most rain in any `length` days in a row, and when it ended.

    Runs with a missing day are left out. There is no answer if more than a fifth of runs are.
    """
    gap = np.isnan(rain)
    zero = np.zeros((1, rain.shape[1]))
    run = np.cumsum(np.vstack([zero, np.where(gap, 0, rain).astype("float64")]), axis=0)
    gaps = np.cumsum(np.vstack([zero, gap]), axis=0)
    run = np.where(gaps[length:] > gaps[:-length], -1, run[length:] - run[:-length])
    known = (run >= 0).mean(axis=0) >= 0.8
    return np.where(known, run.max(axis=0), np.nan), np.where(known, run.argmax(axis=0), -1)


def storms(a, b):
    """The wettest day and wettest five days of a year in each product, and if the day is the same."""
    (day_a, when_a), (day_b, when_b) = wettest(a, 1), wettest(b, 1)
    same = np.where(when_a < 0, np.nan, when_a == when_b)
    return np.stack([day_a, day_b, wettest(a, 5)[0], wettest(b, 5)[0], same])


def storm_scores(years):
    """Scores from `storms` for several years, as (years, 5, squares). At least half must be known."""
    gap = np.isnan(years).any(axis=1, keepdims=True)
    enough = (~gap).mean(axis=0) >= 0.5
    with np.errstate(invalid="ignore", divide="ignore"):
        mean = np.where(gap, 0, years).sum(axis=0) / (~gap).sum(axis=0)
    day_a, day_b, five_a, five_b, same = np.where(enough, mean, np.nan)
    return {
        "wettest_day_diff_pct": 100 * (day_a / day_b - 1),
        "wettest_five_diff_pct": 100 * (five_a / five_b - 1),
        "same_wettest_day_pct": 100 * same,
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


def compare(products, a, b, place, periods, years_apart, out):
    """Write three files for a pair: a summary by group, the years, and every 10 km square."""
    kept = {}  # size: year: (sums for each season, storms)
    for start in sorted({y for starts in periods.values() for y in starts}):
        first, second = products.pair(a, b, start)
        season = water_year(start).month.map(SEASONS).to_numpy()
        for size, across in BLOCKS.items():
            x, y = to_blocks(first, across), to_blocks(second, across)
            parts = {s: sums(x[season == s], y[season == s]) for s in ALL_SEASONS[1:]}
            kept.setdefault(size, {})[start] = parts, storms(x, y)
    summary, squares = [], []
    for size, across in BLOCKS.items():
        ny, nx = len(Y) // across, len(X) // across
        row, col = (v.ravel() for v in np.mgrid[:ny, :nx])
        region = place[(row * across + across // 2) * len(X) + col * across + across // 2]
        # Single years are kept for the main size only, and are not split by season.
        for period, starts in (periods | (years_apart if size == MAIN_SIZE else {})).items():
            chosen = [kept[size][s] for s in starts]
            storm = storm_scores(np.stack([c[1] for c in chosen]))
            for season in ALL_SEASONS[:1] if period in years_apart else ALL_SEASONS:
                wanted = ALL_SEASONS[1:] if season == "All year" else (season,)
                values = scores(sum(c[0][s] for c in chosen for s in wanted))
                if season == "All year":
                    values |= storm
                summary.append(
                    summarise(values, region, size_km=size, period=period, season=season)
                )
                # Maps show decades for long records, and seasons for short ones.
                if size == MAIN_SIZE and period in periods and (season == "All year" or len(periods) == 1):
                    edge = across * SIZE
                    table = pd.DataFrame({
                        "x": (X[0] - SIZE / 2 + (col + 0.5) * edge).astype(int),
                        "y": (Y[0] - SIZE / 2 + (row + 0.5) * edge).astype(int),
                        "region": region, **values, "period": period, "season": season,
                    })
                    squares.append(table.dropna(subset=["region", "total_diff_pct"]))
    order = ["size_km", "period", "season", "region", "measure"]
    table = pd.concat(summary)[[*order, "squares", "median", "tenth", "ninetieth"]].round(3)
    single = table.period.isin(list(years_apart))
    table[~single].to_csv(out / f"{a}-{b}-summary.csv", index=False)
    table[single].drop(columns=["size_km", "season"]).rename(
        columns={"period": "water_year"}
    ).to_csv(out / f"{a}-{b}-years.csv", index=False)
    squares = pd.concat(squares)
    squares.round(1).assign(correlation=squares.correlation.round(3)).to_csv(
        out / f"{a}-{b}-squares.csv", index=False
    )


def main(data, results, *wanted):
    """Name pairs, such as radar-era5, to make only those."""
    out = results / "grid"
    out.mkdir(exist_ok=True)
    catchments, products = pd.read_csv(results / "catchments.csv"), Products(data)
    main_years = PERIODS["Main period"]
    for a, b in LONG_PAIRS + SHORT_PAIRS:
        if wanted and f"{a}-{b}" not in wanted:
            continue
        if (a, b) in LONG_PAIRS:
            compare(products, a, b, places(catchments), PERIODS, YEARS, out)
        else:
            both_islands = places(catchments, Path("assets/land.json"))
            single = {str(y): range(y, y + 1) for y in main_years}
            if "haduk_grid" in (a, b):  # its squares on the border hold rain from the northern side
                both_islands[both_islands == IRELAND] = NORTHERN_IRELAND
            compare(products, a, b, both_islands, {"Main period": main_years}, single, out)
        print(a, b, flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), *sys.argv[3:])

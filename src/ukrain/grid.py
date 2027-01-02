"""Put daily rainfall products on one 5 km grid for Great Britain and Ireland.

The grid is HadUK-Grid's own 5 km grid (British National Grid), which also covers the island of
Ireland. Comparisons use 10 km squares, each made of four of these (docs/adr/0012).

CEH-GEAR is stored in blocks of 365 days. The block that holds September 2016 also holds later
days from the locked period (docs/adr/0005). They are dropped as the block is read.

Run: uv run python -m ukrain.grid data 1961 2015   (the years in which each water year starts)
"""

import io
import json
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr
from numcodecs import Blosc
from pyproj import Transformer

SIZE = 5000
X = np.arange(-200_000, 700_000, SIZE) + SIZE // 2
Y = np.arange(-200_000, 1_250_000, SIZE) + SIZE // 2
LAST_DAY = pd.Timestamp("2016-09-30")  # the next six years are locked

GEAR = "https://fdri-o.s3-ext.jc.rl.ac.uk/geardaily/"
GEAR_PARTS = {
    "GB/geardaily_fulloutput_yearly_100km_chunks.zarr": "EPSG:27700",
    "NI/geardaily_NI_fulloutput_yearly_100km_chunks.zarr": "EPSG:29901",
}
HADUK = (
    "https://dap.ceda.ac.uk/badc/ukmo-hadobs/data/insitu/MOHC/HadOBS/HadUK-Grid/v1.3.2.ceda/"
    "5km/rainfall/day/v20260512/"
)


def fetch(url, tries=6):
    """Read a file, waiting longer after each failure. A file that is not there fails at once."""
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=120) as response:
                return response.read()
        except OSError as error:
            if attempt == tries - 1 or getattr(error, "code", None) == 404:
                raise
            time.sleep(5 * 2**attempt)


def water_year(start):
    """The days from 1 October of `start` to 30 September of the next year."""
    days = pd.date_range(f"{start}-10-01", f"{start + 1}-09-30")
    if days[-1] > LAST_DAY:
        raise ValueError(f"The water year from October {start} is locked (docs/adr/0005)")
    return days


def square_of(easting, northing):
    """The number of the 5 km square that holds each point, or -1 outside the grid."""
    col = np.floor((np.asarray(easting) - X[0]) / SIZE + 0.5).astype(int)
    row = np.floor((np.asarray(northing) - Y[0]) / SIZE + 0.5).astype(int)
    inside = (col >= 0) & (col < len(X)) & (row >= 0) & (row < len(Y))
    return np.where(inside, row * len(X) + col, -1)


def add_to_squares(values, square, total, count):
    """Add rain (days, points) to the running total and count (days, squares). Gaps are skipped."""
    use = square >= 0
    for day, rain in enumerate(values[:, use]):
        good = np.isfinite(rain)
        total[day] += np.bincount(square[use][good], rain[good], total.shape[1])
        count[day] += np.bincount(square[use][good], minlength=total.shape[1])


def to_dataset(days, rain, count):
    shape = len(days), len(Y), len(X)
    return xr.Dataset(
        {
            "rain": (("time", "y", "x"), rain.reshape(shape).astype("float32")),
            "cells": (("y", "x"), count.max(axis=0).reshape(shape[1:]).astype("int16")),
        },
        {"time": days, "y": Y, "x": X},
    )


def gear_year(start):
    """CEH-GEAR for one water year. Each rain day starts at 09:00."""
    days = water_year(start)
    total = np.zeros((len(days), len(Y) * len(X)))
    count = np.zeros_like(total)
    for part, crs in GEAR_PARTS.items():
        meta = json.loads(fetch(GEAR + part + "/.zmetadata"))["metadata"]
        codec = Blosc()
        scale = meta["rainfall_amount/.zattrs"]["scale_factor"]  # stored in tenths of mm

        def array(name, block, meta=meta, part=part, codec=codec):
            info = meta[f"{name}/.zarray"]
            raw = codec.decode(fetch(f"{GEAR}{part}/{name}/{block}"))
            return np.frombuffer(raw, info["dtype"]).reshape(info["chunks"])

        x, y = array("x", "0"), array("y", "0")
        first = pd.Timestamp("1800-01-01") + pd.Timedelta(days=float(array("time", "0")[0]))
        offset = (days[0] - first).days
        _, rows, cols = meta["rainfall_amount/.zarray"]["shape"]
        to_grid = Transformer.from_crs(crs, "EPSG:27700", always_xy=True)

        jobs = [
            (t, r, c)
            for t in range(offset // 365, (offset + len(days) - 1) // 365 + 1)
            for r in range(-(-rows // 100))
            for c in range(-(-cols // 100))
        ]

        def load(job, offset=offset, array=array, scale=scale):
            t, r, c = job
            lo, hi = max(offset, t * 365), min(offset + len(days), (t + 1) * 365)
            block = array("rainfall_amount", f"{t}.{r}.{c}")[lo - t * 365 : hi - t * 365]
            return lo - offset, r, c, np.where(block < 0, np.nan, block * scale)

        with ThreadPoolExecutor(24) as pool:
            for lo, r, c, block in pool.map(load, jobs):
                ys, xs = y[r * 100 : (r + 1) * 100], x[c * 100 : (c + 1) * 100]
                block = block[:, : len(ys), : len(xs)]
                if np.isnan(block).all():
                    continue
                east, north = to_grid.transform(*np.meshgrid(xs, ys))
                where = slice(lo, lo + len(block))
                add_to_squares(
                    block.reshape(len(block), -1),
                    square_of(east, north).ravel(),
                    total[where],
                    count[where],
                )
    with np.errstate(invalid="ignore"):
        return to_dataset(days, total / count, count)


def haduk_year(start):
    """HadUK-Grid for one water year, already on this grid. Each rain day starts at 09:00."""
    days = water_year(start)

    def download(first):
        last = first + pd.offsets.MonthEnd()
        return fetch(f"{HADUK}rainfall_hadukgrid_uk_5km_day_{first:%Y%m%d}-{last:%Y%m%d}.nc")

    def read(raw):
        with xr.open_dataset(io.BytesIO(raw), engine="h5netcdf") as data:
            rain = data["rainfall"].rename(projection_x_coordinate="x", projection_y_coordinate="y")
            return rain.transpose("time", "y", "x").load()

    with ThreadPoolExecutor(6) as pool:
        files = pool.map(download, pd.date_range(days[0], days[-1], freq="MS"))
        rain = xr.concat([read(raw) for raw in files], "time")
    if not (np.array_equal(rain.x, X) and np.array_equal(rain.y, Y)):
        raise ValueError("HadUK-Grid is not on the expected grid")
    if not (rain.time.dt.floor("D").values == days.values).all():
        raise ValueError(f"HadUK-Grid has missing days in the year from October {start}")
    values = np.where(rain.values < 1e6, rain.values, np.nan).reshape(len(days), -1)
    return to_dataset(days, values, np.isfinite(values))


def era5_rain(raw):
    """Hourly ERA5 rain in mm on its own grid, from every file that has arrived. Labelled by the end."""
    parts = []
    for path in sorted(Path(raw).glob("era5_*.nc")):
        with xr.open_dataset(path) as data:
            parts.append((data["tp"] * 1000).load())
    return xr.concat(parts, "valid_time").sortby("valid_time")


def era5_on_squares(rain):
    """Give each 5 km square the value of the ERA5 cell that holds its centre."""
    to_degrees = Transformer.from_crs("EPSG:27700", "EPSG:4326", always_xy=True)
    lon, lat = (v.ravel() for v in to_degrees.transform(*np.meshgrid(X, Y)))
    east, north = rain.longitude.values, rain.latitude.values  # north runs downwards
    col = np.rint((lon - east[0]) / (east[1] - east[0])).astype(int)
    row = np.rint((lat - north[0]) / (north[1] - north[0])).astype(int)
    inside = (col >= 0) & (col < len(east)) & (row >= 0) & (row < len(north))
    flat = rain.values.reshape(len(rain), -1)
    cell = np.where(inside, row * len(east) + col, 0)
    return np.where(inside, flat[:, cell], np.nan).astype("float32")


def rain_days(rain, hours, days):
    """Daily totals from hourly rain. A rain day is the hours labelled 10:00 to 09:00 of the next day.

    A day with any missing hour is missing.
    """
    out = np.full((len(days), rain.shape[1]), np.nan, "float32")
    for i, day in enumerate(days):
        at = hours.get_indexer(pd.date_range(day + pd.Timedelta(hours=10), periods=24, freq="h"))
        if (at >= 0).all():
            out[i] = rain[at].sum(axis=0)
    return out


PRODUCTS = {"gear": gear_year, "haduk": haduk_year}


def main(folder, first, last):
    out = Path(folder) / "grid"
    out.mkdir(parents=True, exist_ok=True)
    for start in range(int(first), int(last) + 1):
        for name, load in PRODUCTS.items():
            path = out / f"{name}_{start}.nc"
            if path.exists():
                continue
            part = path.with_suffix(".part")
            load(start).to_netcdf(part, encoding={"rain": {"zlib": True, "complevel": 2}})
            part.rename(path)
            print(path, flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])

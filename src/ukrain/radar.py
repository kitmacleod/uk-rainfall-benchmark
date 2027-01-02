"""Hourly rain from the Met Office radar composite, averaged onto the 5 km grid of `ukrain.grid`.

The radar gives rain rate every 5 minutes on a 1 km grid that covers Great Britain and Ireland. An
hour's rain is the average of its twelve rates. Hours are labelled by their end, in UTC, like the other
products. A rate labelled 10:00 belongs to the hour that ends at 10:00.

Run: uv run python -m ukrain.radar data 2006 2015   (the years in which each water year starts)
"""

import gzip
import io
import sys
import tarfile
import zlib
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timedelta
from itertools import repeat
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

from ukrain.grid import SIZE, X, Y, fetch, water_year

SOURCE = "https://dap.ceda.ac.uk/badc/ukmo-nimrod/data/composite/uk-1km/"
MIN_RATES = 10  # of the twelve in an hour
MIN_CELLS = 20  # of the 25 cells of 1 km in a square
HEADER = 4 + 512 + 4  # bytes, with the lengths that Fortran writes before and after each record


def decode(raw):
    """Time, rain rate in 1/32 mm per hour, and the centre of the north-west cell, from a Nimrod file."""
    small = np.frombuffer(raw, ">i2", 31, 4)
    real = np.frombuffer(raw, ">f4", 28, 4 + 62)
    when = datetime(*(int(v) for v in small[:5]))
    rows, cols = int(small[15]), int(small[16])
    if small[11] != 1 or small[12] != 2 or small[23] != 0:
        raise ValueError("Not 2-byte whole numbers from the north-west corner")
    north, row_step, east, col_step = (float(v) for v in real[2:6])
    if row_step != 1000 or col_step != 1000:
        raise ValueError("Not a 1 km grid")
    value = np.frombuffer(raw, ">i2", rows * cols, HEADER + 4).reshape(rows, cols)
    return when, value, east, north


def to_squares(value, east, north):
    """Average 1 km cells, in 1/32 mm per hour, into 5 km squares in mm per hour.

    `east` and `north` are the centre of the first, north-west cell. Negative values are gaps, and so
    are squares with too few cells.
    """
    rows, cols = len(Y) * 5, len(X) * 5
    left = round((east - 500 - (X[0] - SIZE // 2)) / 1000)
    top = round((north - 500 - (Y[0] - SIZE // 2)) / 1000)  # counted from the south of the grid
    bottom = top - len(value) + 1
    r0, r1 = max(0, bottom), min(rows, top + 1)
    c0, c1 = max(0, left), min(cols, left + value.shape[1])
    full = np.full((rows, cols), -1, "int16")
    full[r0:r1, c0:c1] = value[::-1][r0 - bottom : r1 - bottom, c0 - left : c1 - left]
    parts = full.reshape(len(Y), 5, len(X), 5)
    count = (parts >= 0).sum(axis=3, dtype="int8").sum(axis=1)
    total = np.maximum(parts, 0).sum(axis=3, dtype="int32").sum(axis=1)
    return np.where(count >= MIN_CELLS, total / np.maximum(count, 1) / 32, np.nan)


def day_rates(day):
    """Every rate in one day's file, as {time: squares}. A missing day gives nothing."""
    name = f"metoffice-c-band-rain-radar_uk_{day:%Y%m%d}_1km-composite.dat.gz.tar"
    try:
        raw = fetch(f"{SOURCE}{day:%Y}/{name}")
    except OSError as error:
        if getattr(error, "code", None) == 404:
            return {}
        raise RuntimeError(f"Could not read {name}: {error}") from None  # can pass between processes
    out = {}
    with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
        for member in tar:
            packed = tar.extractfile(member).read()
            try:
                when, value, east, north = decode(gzip.decompress(packed))
            except (EOFError, OSError, ValueError, zlib.error) as error:  # empty or cut short: counts as a gap
                print("Left out", member.name, error, flush=True)
                continue
            out[when] = to_squares(value, east, north)
    return out


def hour_sums(rates):
    """Add rates up by the hour that they belong to: the sum and the number of rates."""
    out = {}
    for when, squares in rates.items():
        end = (when - timedelta(minutes=1)).replace(minute=0) + timedelta(hours=1)
        total, count = out.setdefault(end, [np.zeros(squares.shape), np.zeros(squares.shape, int)])
        good = np.isfinite(squares)
        total[good] += squares[good]
        count[good] += 1
    return out


def one_day(day, folder):
    path = folder / f"{day:%Y%m%d}.npz"
    if not path.exists():
        sums = hour_sums(day_rates(day))
        part = path.with_suffix(".part.npz")
        np.savez_compressed(
            part,
            hours=np.array(sorted(sums), "datetime64[h]"),
            total=np.array([sums[h][0] for h in sorted(sums)], "float32"),
            count=np.array([sums[h][1] for h in sorted(sums)], "int8"),
        )
        part.rename(path)
    return path


def join(paths, hours):
    """Hourly rain for the given hours. Midnight's hour is split between two files."""
    shape = len(hours), len(Y), len(X)
    total, count = np.zeros(shape, "float32"), np.zeros(shape, "int8")
    for path in paths:
        with np.load(path) as data:
            if not len(data["hours"]):
                continue
            at = hours.get_indexer(pd.DatetimeIndex(data["hours"]))
            total[at[at >= 0]] += data["total"][at >= 0]
            count[at[at >= 0]] += data["count"][at >= 0]
    rain = np.where(count >= MIN_RATES, total / np.maximum(count, 1), np.nan)
    return xr.Dataset(
        {"rain": (("time", "y", "x"), rain.astype("float32"))}, {"time": hours, "y": Y, "x": X}
    )


def main(data, first, last):
    days_folder = Path(data) / "radar-days"
    days_folder.mkdir(parents=True, exist_ok=True)
    for start in range(int(first), int(last) + 1):
        out = Path(data) / "grid" / f"radar_{start}.nc"
        if out.exists():
            continue
        days = water_year(start)
        # The last rain day ends at 09:00 on 1 October. For 2016 that day is locked, apart from
        # these hours, so the file is not read and the last rain day is left out (docs/adr/0005).
        with ProcessPoolExecutor(6) as pool:  # some are waiting for files while others work
            paths = list(pool.map(one_day, days, repeat(days_folder)))
        hours = pd.date_range(days[0] + pd.Timedelta(hours=1), days[-1] + pd.Timedelta(days=1), freq="h")
        join(paths, hours).to_netcdf(out, encoding={"rain": {"zlib": True, "complevel": 2}})
        print(out, flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])

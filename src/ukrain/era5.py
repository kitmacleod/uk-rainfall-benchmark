"""Fetch ERA5 and ERA5-Land rain for the UK and Ireland, and average it over catchments.

You need a Copernicus account, its licence accepted on the dataset pages, and your key in CDSAPI_KEY.

    uv run python -m ukrain.era5 data

Requests wait in a queue that can take hours. Running the command again carries on where it stopped.
"""
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd
import shapefile
import shapely
import xarray as xr
from pyproj import Transformer

from ukrain import camels

API = "https://cds.climate.copernicus.eu/api/retrieve/v1/"
AREA = [61, -11, 49.5, 2.5]  # north, west, south, east: the UK and Ireland
DATASETS = {
    "era5": ("reanalysis-era5-single-levels", 12,
             {"product_type": ["reanalysis"], "variable": ["total_precipitation", "convective_precipitation"]}),
    "era5land": ("reanalysis-era5-land", 3, {"variable": ["total_precipitation"]}),
}


def requests(names=("era5",)) -> dict[str, tuple[str, dict]]:
    """File name, dataset and request. ERA5-Land allows about three months at a time.

    The last request has only the ten hours that complete the last rain day before the locked years.
    """
    out = {}
    for name, (dataset, months, extra) in ((n, DATASETS[n]) for n in names):
        for first in pd.date_range("2006-10-01", "2016-09-30", freq="MS"):
            if first != camels.START and (first.month - 1) % months:
                continue
            block = [f"{m:02d}" for m in range(first.month, (first.month - 1) // months * months + months + 1)
                     if pd.Timestamp(first.year, m, 1) <= camels.END["daily"]]
            out[f"{name}_{first.year}_{block[0]}.nc"] = dataset, _request(extra, first.year, block, 31, 24)
        out[f"{name}_2016_10.nc"] = dataset, _request(extra, 2016, ["10"], 1, 10)
    return out


def _request(extra: dict, year: int, months: list[str], days: int, hours: int) -> dict:
    return extra | {"year": [str(year)], "month": months, "day": [f"{d:02d}" for d in range(1, days + 1)],
                    "time": [f"{h:02d}:00" for h in range(hours)], "area": AREA,
                    "data_format": "netcdf", "download_format": "unarchived"}


def _call(path: str, body: dict | None = None) -> dict:
    headers = {"PRIVATE-TOKEN": os.environ["CDSAPI_KEY"], "Content-Type": "application/json"}
    data = json.dumps(body).encode() if body else None
    with urllib.request.urlopen(urllib.request.Request(API + path, data, headers), timeout=120) as r:
        return json.load(r)


def download(raw: Path) -> None:
    """Ask for every missing file at once, then collect them as they become ready."""
    raw.mkdir(parents=True, exist_ok=True)
    record = raw / "jobs.json"
    jobs = json.loads(record.read_text()) if record.exists() else {}
    for name, (dataset, inputs) in requests().items():
        if name not in jobs and not (raw / name).exists():
            jobs[name] = _call(f"processes/{dataset}/execution", {"inputs": inputs})["jobID"]
            record.write_text(json.dumps(jobs))
    while waiting := [n for n in jobs if not (raw / n).exists()]:
        for name in waiting:
            status = _call(f"jobs/{jobs[name]}")["status"]
            if status in ("failed", "rejected", "dismissed"):
                raise RuntimeError(f"{name}: request {status}")
            if status == "successful":
                part = raw / f"{name}.part"
                part.write_bytes(camels.fetch(_call(f"jobs/{jobs[name]}/results")["asset"]["value"]["href"]))
                part.replace(raw / name)
        time.sleep(60)


def catchment_shapes(data: Path) -> dict[str, shapely.Geometry]:
    """Catchment outlines in longitude and latitude."""
    folder = data / "boundaries"
    folder.mkdir(exist_ok=True)
    for name, sha in camels.listing().items():
        if name.startswith("Catchment_Boundaries/") and not (folder / Path(name).name).exists():
            (folder / Path(name).name).write_bytes(camels.fetch(camels.BASE + name, sha))
    to_degrees = Transformer.from_crs(27700, 4326, always_xy=True).transform
    with shapefile.Reader(str(folder / "camels_gb_v2_catchment_boundaries.shp")) as r:
        return {str(int(float(s.record[0]))): shapely.make_valid(
            shapely.transform(shapely.geometry.shape(s.shape.__geo_interface__), to_degrees, interleaved=False))
            for s in r.iterShapeRecords()}


def cell_weights(shapes: dict[str, shapely.Geometry], lat: np.ndarray, lon: np.ndarray,
                 valid: np.ndarray) -> np.ndarray:
    """Share of each catchment in each grid cell, catchments down and flattened cells across.

    Cells without data, which are sea in ERA5-Land, are left out and the other shares scaled up.
    """
    half = abs(lat[1] - lat[0]) / 2
    x, y = np.meshgrid(lon, lat)
    cells = shapely.box(x - half, y - half, x + half, y + half).ravel()
    tree = shapely.STRtree(cells)
    weights = np.zeros((len(shapes), cells.size))
    for row, shape in zip(weights, shapes.values(), strict=True):
        hit = tree.query(shape, predicate="intersects")
        row[hit] = shapely.area(shapely.intersection(cells[hit], shape)) * np.cos(np.radians(y.ravel()[hit]))
    weights *= valid.ravel()
    return weights / weights.sum(axis=1, keepdims=True)


def hourly_from_land(total: np.ndarray, hour: np.ndarray) -> np.ndarray:
    """ERA5-Land adds up rain from midnight. The 00:00 value closes the day before."""
    step = np.diff(total, axis=0, prepend=np.nan * total[:1])
    return np.where((hour == 1)[:, None], total, step).clip(min=0)


def average(raw: Path, name: str, shapes: dict[str, shapely.Geometry]) -> dict[str, pd.DataFrame]:
    """Hourly rain in mm for each catchment. Hours are labelled by their end, as in CAMELS-GB v2."""
    parts: dict[str, list[pd.DataFrame]] = {}
    weights = None
    for f in sorted(raw.glob(f"{name}_*.nc")):
        with xr.open_dataset(f) as d:
            for v in [v for v in ("tp", "cp") if v in d]:
                grid = d[v].to_numpy().astype("float64")
                if weights is None:
                    valid = ~np.isnan(grid[0])
                    weights = cell_weights(shapes, d.latitude.to_numpy(), d.longitude.to_numpy(), valid)
                flat = np.nan_to_num(grid.reshape(len(grid), -1)) * 1000
                parts.setdefault(v, []).append(
                    pd.DataFrame(flat @ weights.T, index=d.valid_time.to_index(), columns=list(shapes)))
    out = {v: pd.concat(p).sort_index() for v, p in parts.items()}
    if name == "era5land":
        t = out["tp"].asfreq("h")
        out["tp"] = pd.DataFrame(hourly_from_land(t.to_numpy(), t.index.hour.to_numpy()), t.index, t.columns)
    return out


def main(data: Path) -> None:
    download(data / "raw")
    shapes = catchment_shapes(data)
    for name, stem in (("era5", "era5"),):  # ERA5-Land, ("era5land", "era5_land"), follows in a later version
        for v, table in average(data / "raw", name, shapes).items():
            file = f"{stem}.parquet" if v == "tp" else f"{stem}_convective.parquet"
            table.astype("float32").to_parquet(data / file)


if __name__ == "__main__":
    main(Path(sys.argv[1]))

"""Fetch the four rainfall products held in CAMELS-GB v2, as catchment averages.

Each source file is checked against its published SHA-256, cut to the main comparison period
(docs/adr/0005) and then dropped, so later, locked years are never stored.

    uv run python -m ukrain.camels data
"""
import hashlib
import io
import json
import sys
import time
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

BASE = "https://catalogue.ceh.ac.uk/datastore/eidchub/9a46d428-958f-4ac1-86eb-94eee70c0955/"
# The list of files and their checksums is published only inside this zip.
SUPPORTING = "https://data-package.ceh.ac.uk/sd/9a46d428-958f-4ac1-86eb-94eee70c0955.zip"
CONNECTIONS = 4
START = pd.Timestamp("2006-10-01")
# The last rain day starts at 09:00 on 30 September 2016. Hours are labelled by their end.
END = {"daily": pd.Timestamp("2016-09-30"), "hourly": pd.Timestamp("2016-10-01 09:00")}
COLUMNS = {
    "daily": {"precipitation_cehgear": "ceh_gear", "precipitation_haduk": "haduk_grid"},
    "hourly": {"precipitation_cehgear": "ceh_gear1hr", "precipitation_gradgb": "grad_gb"},
}


def fetch(url: str, sha256: str | None = None, retries: int = 4) -> bytes:
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                body = r.read()
            if sha256 is None or hashlib.sha256(body).hexdigest() == sha256:
                return body
            problem = ValueError(f"{url}: checksum does not match the published one")
        except OSError as e:
            problem = e
        time.sleep(2**attempt)
    raise problem


def listing() -> dict[str, str]:
    """Published file names and checksums."""
    with zipfile.ZipFile(io.BytesIO(fetch(SUPPORTING))) as z:
        name = next(n for n in z.namelist() if n.endswith("ro-crate-metadata.json"))
        graph = json.loads(z.read(name))["@graph"]
    return {e["@id"].removeprefix("data/"): e["sha256"] for e in graph
            if e["@id"].startswith("data/") and "sha256" in e}


def cut(body: bytes, step: str) -> pd.DataFrame:
    """Rain in mm per step for the main period, with this project's product names."""
    names = COLUMNS[step]
    df = pd.read_csv(io.BytesIO(body), usecols=["date", *names], index_col="date")
    df.index = pd.to_datetime(df.index)
    return df.loc[START:END[step]].rename(columns=names).astype("float32")


def main(dest: Path) -> None:
    files = listing()
    (dest / "attributes").mkdir(parents=True, exist_ok=True)
    for name, sha in files.items():
        if name.lower().endswith(".csv") and "timeseries" not in name.lower():
            (dest / "attributes" / Path(name).name).write_bytes(fetch(BASE + name, sha))

    def one(item: tuple[str, str]) -> None:
        name, sha = item
        step = "hourly" if "/hourly/" in name else "daily"
        out = dest / step / f"{name.split('_timeseries_')[1].split('_')[0]}.parquet"
        if out.exists():
            return
        out.parent.mkdir(parents=True, exist_ok=True)
        part = out.with_suffix(".part")
        cut(fetch(BASE + name, sha), step).to_parquet(part)
        part.replace(out)

    series = [i for i in files.items() if "hydro-meteorological/" in i[0] and i[0].endswith(".csv")]
    with ThreadPoolExecutor(CONNECTIONS) as pool:
        list(pool.map(one, series))


if __name__ == "__main__":
    main(Path(sys.argv[1]))

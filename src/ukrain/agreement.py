"""Compare rainfall products with each other. This measures agreement, never which one is right.

    uv run python -m ukrain.agreement data results
"""
import sys
from concurrent.futures import ThreadPoolExecutor
from itertools import repeat
from pathlib import Path

import numpy as np
import pandas as pd

from ukrain import groups

# British rainfall days run from 09:00 to 09:00 UTC. In CAMELS-GB v2 an hour is labelled by its end, so
# the first hour of a day is labelled 10:00. `check_labels` shows the evidence.
FIRST_LABEL = 10
WET_HOUR = 0.1  # mm
TOP_SHARE = 0.001  # the heaviest 0.1% of hours, about 9 hours a year
MIN_DAYS = 30  # fewest shared days for a catchment to count in a group
MIN_CATCHMENTS = 10
DAILY_PAIRS = [("haduk_grid", "ceh_gear"), ("grad_gb", "ceh_gear"), ("grad_gb", "haduk_grid"),
               ("era5", "ceh_gear"), ("era5", "grad_gb"), ("era5_land", "ceh_gear"), ("era5_land", "era5")]
HOURLY_PAIRS = [("grad_gb", "ceh_gear1hr"), ("era5", "ceh_gear1hr"), ("era5", "grad_gb")]
SPLITS = [(s, "All days") for s in ("All year", "Winter", "Spring", "Summer", "Autumn")]
SPLITS += [("All year", k) for k in ("Mostly frontal", "Mixed origin", "Mostly convective",
                                     "Widespread", "Mixed", "Patchy")]
KINDS = [k for _, k in SPLITS[5:]] + ["Dry"]
DAY_MAKERS = ("ceh_gear", "haduk_grid", "grad_gb")  # the products that decide how widely rain fell


def load(data: Path) -> dict[str, pd.DataFrame]:
    """One table per product: time down, gauges across."""
    tables: dict[str, dict[str, pd.Series]] = {}
    for step in ("daily", "hourly"):
        for f in sorted((data / step).glob("*.parquet")):
            for product, series in pd.read_parquet(f).items():
                tables.setdefault(product, {})[f.stem] = series
    for product in ("era5", "era5_land", "era5_convective"):
        tables[product] = pd.read_parquet(data / f"{product}.parquet")
    shared = sorted(set.intersection(*(set(t) for t in tables.values())), key=int)
    return {p: pd.DataFrame({g: t[g] for g in shared}) for p, t in tables.items()}


def to_days(hourly: pd.DataFrame, start: int = FIRST_LABEL) -> pd.DataFrame:
    """Daily totals, dated by when the rain day starts. Any missing hour makes a day missing."""
    shifted = hourly.set_axis(hourly.index - pd.Timedelta(hours=start))
    return shifted.resample("1D").sum(min_count=24)


def compare(a: np.ndarray, b: np.ndarray, hourly: bool = False) -> pd.DataFrame:
    """Scores of `a` against `b` for each column, over the rows where neither is missing."""
    missing = np.isnan(a) | np.isnan(b)
    n = (~missing).sum(axis=0)
    x, y = np.where(missing, 0, a), np.where(missing, 0, b)
    sx, sy = x.sum(axis=0), y.sum(axis=0)
    with np.errstate(divide="ignore", invalid="ignore"):
        cov = (x * y).sum(axis=0) - sx * sy / n
        var = ((x**2).sum(axis=0) - sx**2 / n) * ((y**2).sum(axis=0) - sy**2 / n)
        out = {
            "n": n,
            "total_diff_pct": 100 * (sx / sy - 1),
            "correlation": cov / np.sqrt(var),
            # The share of rain that the two put in different days or hours, or differ on in amount.
            "mismatch_pct": 100 * np.abs(x - y).sum(axis=0) / (sx + sy),
        }
        if hourly:  # how often it rains, how hard, and the heaviest hours
            p, q = _wetness(x, missing), _wetness(y, missing)
            out |= {f"{k}_diff_pct": 100 * (p[k] / q[k] - 1) for k in p}
    return pd.DataFrame(out).replace([np.inf, -np.inf], np.nan)


def _wetness(v: np.ndarray, missing: np.ndarray) -> dict[str, np.ndarray]:
    wet = v >= WET_HOUR
    top = []
    for column, gap in zip(v.T, missing.T, strict=True):
        kept = column[~gap]
        k = max(1, round(kept.size * TOP_SHARE))
        top.append(np.partition(kept, -k)[-k:].mean() if kept.size else np.nan)
    hours = wet.sum(axis=0)
    return {"wet_hours_pct": hours / (~missing).sum(axis=0), "wet_intensity": (v * wet).sum(axis=0) / hours,
            "heaviest": np.array(top)}


def daily_tables(t: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """The daily products. CEH-GEAR1hr is left out, because its days are CEH-GEAR's."""
    days = {"ceh_gear": t["ceh_gear"], "haduk_grid": t["haduk_grid"],
            **{p: to_days(t[p]) for p in ("grad_gb", "era5", "era5_land") if p in t}}
    index = days["ceh_gear"].index
    return {k: v.reindex(index) for k, v in days.items()}


def kinds_of_day(t: dict[str, pd.DataFrame], days: dict[str, pd.DataFrame],
                 info: pd.DataFrame) -> list[pd.DataFrame]:
    """Two labels for each region and day: where the rain came from, and how widely it fell."""
    mean = sum(days[p] for p in DAY_MAKERS) / len(DAY_MAKERS)
    region = info.region.reindex(mean.columns)
    convective = to_days(t["era5_convective"]).reindex(mean.index)
    return [groups.rain_origin(days["era5"], convective, mean, region), groups.rain_spread(mean, region)]


def days_of_each_kind(kinds: list[pd.DataFrame]) -> pd.DataFrame:
    """Percentage of days of each kind in each season, averaged over regions."""
    season = kinds[0].index.month.map(groups.SEASONS)
    known = kinds[1].notna()
    return pd.DataFrame({
        k: 100 * ((kind == k).groupby(season).sum() / known.groupby(season).sum()).mean(axis=1)
        for kind in kinds for k in KINDS if (kind == k).any(axis=None)}).rename_axis("season").reset_index()


def extra_rain(days: dict[str, pd.DataFrame], info: pd.DataFrame) -> pd.DataFrame:
    """Which days hold the difference between a product and CEH-GEAR, by size and spread of the day.

    The size of a day is the average of the two products. The spread is worked out from each product in
    turn, to check that the choice does not make the result.
    """
    use = np.logical_and.reduce([v.notna().to_numpy() for v in days.values()])
    b = days["ceh_gear"].where(use)
    sources = {"all three products": sum(days[p] for p in DAY_MAKERS) / 3, **{p: days[p] for p in DAY_MAKERS}}
    spread = {k: groups.rain_spread(v, info.region)[info.region.reindex(b.columns)].to_numpy()
              for k, v in sources.items()}
    rows = []
    for product in ("grad_gb", "era5"):
        a = days[product].where(use)
        size = (a + b) / 2
        cells = [("Size of day, mm", f"{lo} to {hi}" if hi < np.inf else f"{lo} or more",
                  (size >= lo) & (size < hi)) for lo, hi in ((0, 1), (1, 5), (5, 10), (10, 20), (20, np.inf))]
        cells += [(f"Type of day, from {name}", k, kind == k)
                  for name, kind in spread.items() for k in ("Widespread", "Mixed", "Patchy", "Dry")]
        for split, value, cell in cells:
            x, y = a.where(cell).sum(), b.where(cell).sum()
            rows.append((product, split, value, 100 * (x / y.where(y > 0) - 1).median(),
                         100 * (y / b.sum()).median(), 100 * (x - y).sum() / b.sum().sum()))
    return pd.DataFrame(rows, columns=["product", "split", "value", "total_diff_pct", "share_of_rain_pct",
                                       "points_of_total_pct"])


def by_catchment(t: dict[str, pd.DataFrame], days: dict[str, pd.DataFrame], kinds: list[pd.DataFrame],
                 info: pd.DataFrame) -> pd.DataFrame:
    """Every comparison, by season and by kind of day. Only days that every product has are used."""
    gauges, index = days["ceh_gear"].columns, days["ceh_gear"].index
    shared = np.logical_and.reduce([v.notna().to_numpy() for v in days.values()])
    region = info.region.reindex(gauges)
    kinds_wide = [k[region].to_numpy() for k in kinds]
    season = index.month.map(groups.SEASONS).to_numpy()
    hours = t["grad_gb"].index
    day_of = index.get_indexer((hours - pd.Timedelta(hours=FIRST_LABEL)).normalize())
    day = {p: v.to_numpy("float64") for p, v in days.items()}
    hour = {p: t[p].reindex(hours).to_numpy("float64") for p in {p for pair in HOURLY_PAIRS for p in pair}}
    out = []
    for s, k in SPLITS:
        use = shared.copy()
        if s != "All year":
            use &= (season == s)[:, None]
        if k != "All days":
            use &= np.logical_or.reduce([w == k for w in kinds_wide])
        enough = use.sum(axis=0) >= MIN_DAYS
        use_hour = (day_of >= 0)[:, None] & use[day_of]
        for step, pairs, v, cells in (("day", DAILY_PAIRS, day, use), ("hour", HOURLY_PAIRS, hour, use_hour)):
            # Dropping rows that no catchment uses makes the seasons and rarer kinds of day quicker.
            rows = cells.any(axis=1)
            cut = {p: np.where(cells[rows], v[p][rows], np.nan) for p in {p for pair in pairs for p in pair}}
            with ThreadPoolExecutor() as pool:
                scores = pool.map(compare, [cut[a] for a, _ in pairs], [cut[b] for _, b in pairs],
                                  repeat(step == "hour"))
                out += [x.set_axis(gauges)[enough].assign(step=step, a=a, b=b, season=s, days=k)
                        for (a, b), x in zip(pairs, scores, strict=False)]
    return pd.concat(out).rename_axis("gauge").reset_index()


def summarise(scores: pd.DataFrame, info: pd.DataFrame, draws: int = 1000, seed: int = 1) -> pd.DataFrame:
    """Median, spread between catchments and a 95% range for the median, for every group.

    The range comes from resampling whole regions, because neighbouring catchments share weather. It is
    left out for groups found in fewer than five regions.
    """
    rng = np.random.default_rng(seed)
    d = scores.merge(info[["region", "area", "height"]], left_on="gauge", right_index=True)
    measures = [c for c in scores if c in ("total_diff_pct", "correlation", "mismatch_pct")
                or c.startswith(("wet_", "heaviest_"))]
    key = ["step", "a", "b", "season", "days"]
    frames = [d.assign(group="Everywhere", value="Everywhere")]
    frames += [d.assign(group=g, value=d[g]) for g in ("region", "area", "height")]
    rows = []
    for k, g in pd.concat(frames).groupby([*key, "group", "value"], sort=False):
        for m in measures:
            v = g[["region", m]].dropna()
            if len(v) < MIN_CATCHMENTS:
                continue
            lo, hi = _range_of_median(v[m].to_numpy(), v.region.to_numpy(), draws, rng)
            rows.append((*k, m, len(v), v[m].median(), lo, hi, v[m].quantile(0.1), v[m].quantile(0.9)))
    return pd.DataFrame(rows, columns=[*key, "group", "value", "measure", "catchments", "median",
                                       "range_low", "range_high", "tenth", "ninetieth"])


def _range_of_median(v: np.ndarray, region: np.ndarray, draws: int,
                     rng: np.random.Generator) -> tuple[float, float]:
    """A 95% range from drawing whole regions with replacement."""
    names, member = np.unique(region, return_inverse=True)
    if len(names) < 5:
        return np.nan, np.nan
    order = np.argsort(v)
    drawn = rng.multinomial(len(names), np.full(len(names), 1 / len(names)), size=draws)
    count = drawn[:, member[order]].cumsum(axis=1)  # how many drawn values are at or below each value
    middle = (count >= (count[:, -1:] + 1) / 2).argmax(axis=1)
    return tuple(np.percentile(v[order][middle], [2.5, 97.5]))


def check_labels(t: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Which hour label starts a rain day, and whether the hourly products are in step."""
    rows = []
    gear1, grad = t["ceh_gear1hr"], t["grad_gb"]
    for product, name in (("era5", "ERA5"), ("era5_land", "ERA5-Land")):
        for lag in range(-2, 3):
            rows.append((f"{name} v CEH-GEAR1hr, correlation", f"{name} moved {lag:+d} h",
                         float(t[product].shift(lag).corrwith(gear1).median())))
    for start in range(7, 12):
        d = to_days(gear1, start).reindex(t["ceh_gear"].index)
        rows.append(("CEH-GEAR1hr day minus CEH-GEAR, mean size, mm", f"first hour labelled {start:02d}:00",
                     float(np.nanmedian((d - t["ceh_gear"]).abs().mean()))))
        d = to_days(grad, start).reindex(t["ceh_gear"].index)
        rows.append(("GRaD-GB day v CEH-GEAR, correlation", f"first hour labelled {start:02d}:00",
                     float(d.corrwith(t["ceh_gear"]).median())))
    for lag in range(-2, 3):
        rows.append(("GRaD-GB v CEH-GEAR1hr, correlation", f"GRaD-GB moved {lag:+d} h",
                     float(grad.shift(lag).corrwith(gear1).median())))
        if abs(lag) < 2:
            rows.append(("HadUK-Grid v CEH-GEAR, correlation", f"HadUK-Grid moved {lag:+d} day",
                         float(t["haduk_grid"].shift(lag).corrwith(t["ceh_gear"]).median())))
    return pd.DataFrame(rows, columns=["check", "setting", "value"]).sort_values(["check", "setting"])


def main(data: Path, results: Path) -> None:
    results.mkdir(exist_ok=True)
    info = groups.catchments(pd.read_csv(data / "attributes" / "camels_gb_v2_topographic_attributes.csv"))
    t = load(data)
    days = daily_tables(t)
    kinds = kinds_of_day(t, days, info)
    check_labels(t).round(4).to_csv(results / "time-labels.csv", index=False)
    days_of_each_kind(kinds).round(1).to_csv(results / "kinds-of-day.csv", index=False)
    extra_rain(days, info).round(1).to_csv(results / "extra-rain.csv", index=False)
    scores = by_catchment(t, days, kinds, info)
    folder = results / "by-catchment"  # one file for each pair, so that the website loads only what it shows
    folder.mkdir(exist_ok=True)
    for (step, a, b), pair in scores.groupby(["step", "a", "b"]):
        pair.dropna(axis=1, how="all").round(3).to_csv(folder / f"{step}-{a}-{b}.csv", index=False)
    summarise(scores, info).round(3).to_csv(results / "agreement-summary.csv", index=False)
    info.round(3).to_csv(results / "catchments.csv")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))

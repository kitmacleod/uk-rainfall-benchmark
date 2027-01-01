"""Compare rainfall products with each other. This measures agreement, never which one is right.

    uv run python -m ukrain.agreement data results
"""
import sys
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
DAILY_PAIRS = [("haduk_grid", "ceh_gear"), ("grad_gb", "ceh_gear"), ("grad_gb", "haduk_grid")]


def load(data: Path) -> dict[str, pd.DataFrame]:
    """One table per product: time down, gauges across."""
    tables: dict[str, dict[str, pd.Series]] = {}
    for step in ("daily", "hourly"):
        for f in sorted((data / step).glob("*.parquet")):
            for product, series in pd.read_parquet(f).items():
                tables.setdefault(product, {})[f.stem] = series
    shared = sorted(set.intersection(*(set(t) for t in tables.values())), key=int)
    return {p: pd.DataFrame({g: t[g] for g in shared}) for p, t in tables.items()}


def to_days(hourly: pd.DataFrame, start: int = FIRST_LABEL) -> pd.DataFrame:
    """Daily totals, dated by when the rain day starts. Any missing hour makes a day missing."""
    shifted = hourly.set_axis(hourly.index - pd.Timedelta(hours=start))
    return shifted.resample("1D").sum(min_count=24)


def compare(a: pd.DataFrame, b: pd.DataFrame, use: pd.DataFrame | np.ndarray) -> pd.DataFrame:
    """Scores of `a` against `b` for each catchment, over the cells where `use` is true."""
    use = np.asarray(use) & a.notna().to_numpy() & b.notna().to_numpy()
    x, y = a.where(use), b.where(use)
    n = use.sum(axis=0)
    dx, dy = x - x.mean(), y - y.mean()
    out = pd.DataFrame({
        "n": n,
        "total_diff_pct": 100 * (x.sum() / y.sum().where(y.sum() > 0) - 1),
        "correlation": (dx * dy).sum() / np.sqrt((dx**2).sum() * (dy**2).sum()).replace(0, np.nan),
        # The share of rain that the two put in different days or hours, or differ on in amount.
        "mismatch_pct": 100 * (x - y).abs().sum() / (x.sum() + y.sum()).replace(0, np.nan),
    })
    return out


def compare_hours(a: pd.DataFrame, b: pd.DataFrame, use: np.ndarray) -> pd.DataFrame:
    """`compare`, plus how often it rains, how hard, and the heaviest hours."""
    out = compare(a, b, use)
    use = np.asarray(use) & a.notna().to_numpy() & b.notna().to_numpy()
    for name, t in (("a", a), ("b", b)):
        v = t.where(use)
        wet = v.where(v >= WET_HOUR)
        out[f"wet_hours_pct_{name}"] = 100 * wet.count() / out.n
        out[f"wet_intensity_{name}"] = wet.mean()
        out[f"heaviest_{name}"] = [_top_mean(v[g].to_numpy()) for g in v]
    for m in ("wet_hours_pct", "wet_intensity", "heaviest"):
        out[f"{m}_diff_pct"] = 100 * (out[f"{m}_a"] / out[f"{m}_b"] - 1)
    return out


def _top_mean(v: np.ndarray) -> float:
    v = v[~np.isnan(v)]
    k = max(1, round(v.size * TOP_SHARE))
    return float(np.partition(v, -k)[-k:].mean()) if v.size else np.nan


def daily_tables(t: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """The three independent daily products. CEH-GEAR1hr is left out: its days are CEH-GEAR's."""
    days = {"ceh_gear": t["ceh_gear"], "haduk_grid": t["haduk_grid"], "grad_gb": to_days(t["grad_gb"])}
    index = days["ceh_gear"].index
    return {k: v.reindex(index) for k, v in days.items()}


def rain_type_days(t: dict[str, pd.DataFrame], info: pd.DataFrame) -> pd.DataFrame:
    """Percentage of days of each type in each season, averaged over regions."""
    kind = groups.rain_type(sum(daily_tables(t).values()) / 3, info.region)
    season = kind.index.month.map(groups.SEASONS)
    return pd.DataFrame({
        k: 100 * ((kind == k).groupby(season).sum() / kind.notna().groupby(season).sum()).mean(axis=1)
        for k in ("Widespread", "Mixed", "Patchy", "Dry")}).rename_axis("season").reset_index()


def extra_rain(t: dict[str, pd.DataFrame], info: pd.DataFrame) -> pd.DataFrame:
    """Where GRaD-GB's extra rain over CEH-GEAR comes from, by size of day and by type of day.

    Types of day are worked out from each product in turn, to check that the choice does not make the
    result.
    """
    days = daily_tables(t)
    use = np.logical_and.reduce([v.notna().to_numpy() for v in days.values()])
    a, b = days["grad_gb"].where(use), days["ceh_gear"].where(use)
    extra = (a.sum() - b.sum()).sum()
    size = (a + b) / 2
    cells = [("Size of day, mm", f"{lo} to {hi}" if hi < np.inf else f"{lo} or more", (size >= lo) & (size < hi))
             for lo, hi in ((0, 1), (1, 5), (5, 10), (10, 20), (20, np.inf))]
    for name, source in {"all three products": sum(days.values()) / 3, **days}.items():
        kind = groups.rain_type(source, info.region)[info.region.reindex(b.columns)].to_numpy()
        cells += [(f"Type of day, from {name}", k, kind == k) for k in ("Widespread", "Mixed", "Patchy", "Dry")]
    rows = []
    for split, value, cell in cells:
        x, y = a.where(cell).sum(), b.where(cell).sum()
        rows.append((split, value, 100 * (x / y.where(y > 0) - 1).median(), 100 * (y / b.sum()).median(),
                     100 * (x - y).sum() / extra))
    return pd.DataFrame(rows, columns=["split", "value", "total_diff_pct", "share_of_rain_pct",
                                       "share_of_extra_pct"])


def by_catchment(t: dict[str, pd.DataFrame], info: pd.DataFrame) -> pd.DataFrame:
    """Every comparison, by season and by type of day."""
    days = daily_tables(t)
    index = days["ceh_gear"].index
    shared = np.logical_and.reduce([v.notna().to_numpy() for v in days.values()])
    kind = groups.rain_type(sum(days.values()) / 3, info.region)
    kind = kind[info.region.reindex(index=days["ceh_gear"].columns)].to_numpy()
    season = index.month.map(groups.SEASONS).to_numpy()

    def cells(s: str, k: str) -> np.ndarray:
        use = shared.copy()
        if s != "All year":
            use &= (season == s)[:, None]
        if k != "All days":
            use &= kind == k
        return use

    hours = t["grad_gb"].index
    day_of = index.get_indexer((hours - pd.Timedelta(hours=FIRST_LABEL)).normalize())
    splits = [(s, "All days") for s in ("All year", "Winter", "Spring", "Summer", "Autumn")]
    splits += [("All year", k) for k in ("Widespread", "Mixed", "Patchy")]
    out = []
    for s, k in splits:
        use = cells(s, k)
        enough = use.sum(axis=0) >= MIN_DAYS
        for a, b in DAILY_PAIRS:
            out.append(compare(days[a], days[b], use)[enough].assign(step="day", a=a, b=b, season=s, days=k))
        hourly = np.where((day_of >= 0)[:, None], use[day_of], False)
        out.append(compare_hours(t["grad_gb"], t["ceh_gear1hr"], hourly)[enough]
                   .assign(step="hour", a="grad_gb", b="ceh_gear1hr", season=s, days=k))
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
            parts = [x.to_numpy() for _, x in v.groupby("region")[m]]
            lo = hi = np.nan
            if len(parts) >= 5:
                med = [np.median(np.concatenate([parts[i] for i in rng.integers(len(parts), size=len(parts))]))
                       for _ in range(draws)]
                lo, hi = np.percentile(med, [2.5, 97.5])
            rows.append((*k, m, len(v), v[m].median(), lo, hi, v[m].quantile(0.1), v[m].quantile(0.9)))
    return pd.DataFrame(rows, columns=[*key, "group", "value", "measure", "catchments", "median",
                                       "range_low", "range_high", "tenth", "ninetieth"])


def check_labels(t: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Which hour label starts a rain day, and whether the hourly products are in step."""
    rows = []
    gear1, grad = t["ceh_gear1hr"], t["grad_gb"]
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
    check_labels(t).round(4).to_csv(results / "time-labels.csv", index=False)
    rain_type_days(t, info).round(1).to_csv(results / "rain-type-days.csv", index=False)
    extra_rain(t, info).round(1).to_csv(results / "extra-rain.csv", index=False)
    scores = by_catchment(t, info)
    scores.round(3).to_csv(results / "agreement-by-catchment.csv", index=False)
    summarise(scores, info).round(3).to_csv(results / "agreement-summary.csv", index=False)
    info.round(3).to_csv(results / "catchments.csv")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))

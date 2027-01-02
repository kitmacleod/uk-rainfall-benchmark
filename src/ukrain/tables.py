"""Write the tables on the results page from results/*.csv, so that they cannot drift apart.

    uv run python -m ukrain.tables [--check]
"""
import re
import sys
from pathlib import Path

import pandas as pd

from ukrain.agreement import DAILY_PAIRS, HOURLY_PAIRS, SPLITS

NAMES = {"ceh_gear": "CEH-GEAR", "haduk_grid": "HadUK-Grid", "grad_gb": "GRaD-GB", "ceh_gear1hr": "CEH-GEAR1hr",
         "era5": "ERA5", "era5_land": "ERA5-Land"}

# The pairs that include radar or ERA5, for October 2006 to September 2016.
SHORT = {"radar-haduk_grid": "Radar against HadUK-Grid", "era5-haduk_grid": "ERA5 against HadUK-Grid",
         "radar-era5": "Radar against ERA5"}


def split_name(season: str, days: str) -> str:
    if days == "Mixed origin":
        return "Frontal and convective rain"
    if days == "Dry":
        return days
    return season if days == "All days" else f"{days} rain"


def pct(v: float) -> str:
    return "0.0%" if abs(v) < 0.05 else f"{v:+.1f}%".replace("-", "−")


def spread(r: pd.Series) -> str:
    return f"{pct(r.median_)} ({pct(r.tenth)} to {pct(r.ninetieth)})"


def markdown(header: list[str], rows: list[list[str]]) -> str:
    lines = [header, ["---"] * len(header), *rows]
    return "\n".join("| " + " | ".join(map(str, r)) + " |" for r in lines) + "\n"


def build(results: Path) -> dict[str, str]:
    s = pd.read_csv(results / "agreement-summary.csv").rename(columns={"median": "median_"})
    s = s[s.group == "Everywhere"].set_index(["step", "a", "b", "season", "days", "measure"]).sort_index()

    known = {k[:5] for k in s.index}

    def get(step: str, a: str, b: str, split: tuple[str, str], measure: str) -> pd.Series:
        return s.loc[(step, a, b, *split, measure)]

    year = SPLITS[0]
    out = {"overall": markdown(
        ["Products, daily", "Difference in total rain", "95% range for that", "Middle 80% of catchments",
         "Rain that does not match", "Correlation"],
        [[f"{NAMES[a]} against {NAMES[b]}", pct((t := get("day", a, b, year, "total_diff_pct")).median_),
          f"{pct(t.range_low)} to {pct(t.range_high)}", f"{pct(t.tenth)} to {pct(t.ninetieth)}",
          f"{get('day', a, b, year, 'mismatch_pct').median_:.1f}%",
          f"{get('day', a, b, year, 'correlation').median_:.3f}"] for a, b in DAILY_PAIRS])}
    for a, b in DAILY_PAIRS:
        p = ("day", a, b)
        out[f"daily-{a}-{b}"] = markdown(
            ["When", "Difference in total rain", "Rain that does not match", "Correlation"],
            [[split_name(*x), spread(get(*p, x, "total_diff_pct")), f"{get(*p, x, 'mismatch_pct').median_:.1f}%",
              f"{get(*p, x, 'correlation').median_:.3f}"] for x in SPLITS if (*p, *x) in known])
    for a, b in HOURLY_PAIRS:
        h = ("hour", a, b)
        out[f"hourly-{a}-{b}"] = markdown(
            ["When", "Wet hours", "Rain per wet hour", "Heaviest hours", "Correlation"],
            [[split_name(*x), *[spread(get(*h, x, f"{m}_diff_pct"))
                                for m in ("wet_hours_pct", "wet_intensity", "heaviest")],
              f"{get(*h, x, 'correlation').median_:.2f}"] for x in SPLITS if (*h, *x) in known])
    labels = pd.read_csv(results / "time-labels.csv")
    out["time-labels"] = markdown(["Check", "Setting", "Value"],
                                  [[r.check, re.sub(r" -(?=\d)", " −", r.setting), f"{r.value:.3f}"] for r in labels.itertuples()])
    kinds = pd.read_csv(results / "kinds-of-day.csv").set_index("season")
    out["kinds-of-day"] = markdown(
        ["Season", *[split_name("", k) for k in kinds]], [[x, *[f"{v:.0f}%" for v in kinds.loc[x]]]
                             for x in ("Winter", "Spring", "Summer", "Autumn")])
    extra = pd.read_csv(results / "extra-rain.csv")
    for product, rows in extra[extra.split.str.startswith("Size")].groupby("product"):
        out[f"day-size-{product}"] = markdown(
            ["Rain that day, mm", f"{NAMES[product]} against CEH-GEAR", "Share of all rain",
             "Part of the total difference, in points"],
            [[r.value, pct(r.total_diff_pct), f"{r.share_of_rain_pct:.0f}%",
              f"{r.points_of_total_pct:+.1f}".replace("-", "−")] for r in rows.itertuples()])
    return out | grid_tables(results / "grid" / "haduk_grid-ceh_gear-summary.csv") | short_tables(results / "grid")


def grid_tables(path: Path) -> dict[str, str]:
    """HadUK-Grid against CEH-GEAR on squares, by decade and by size of square."""
    s = pd.read_csv(path).rename(columns={"median": "median_"})
    s = s[(s.region == "Everywhere") & (s.season == "All year")]

    def row(name: str, chosen: pd.DataFrame) -> list[str]:
        r = chosen.set_index("measure")
        return [name, spread(r.loc["total_diff_pct"]), pct(r.loc["wettest_day_diff_pct"].median_),
                pct(r.loc["wettest_five_diff_pct"].median_), f"{r.loc['mismatch_pct'].median_:.1f}%",
                f"{r.loc['correlation'].median_:.3f}"]

    header = ["Difference in total rain", "On the wettest day", "In the wettest five days",
              "Rain that does not match", "Correlation"]
    decades = {"1960s": "1961 to 1971", "1970s": "1971 to 1981", "1980s": "1981 to 1991", "1990s": "1991 to 2001",
               "2000s": "2001 to 2011", "2010s": "2011 to 2016"}
    return {
        "grid-decades": markdown(["October to September", *header], [
            row(name, s[(s.size_km == 10) & (s.period == d)]) for d, name in decades.items()]),
        "grid-sizes": markdown(["Square", *header], [
            row(f"{k} km", s[(s.size_km == k) & (s.period == "All years")]) for k in (5, 10, 25, 50)]),
    }


def short_tables(folder: Path) -> dict[str, str]:
    """Radar and ERA5 on squares: by region, by size of square and by year."""
    s = pd.concat(pd.read_csv(folder / f"{p}-summary.csv").assign(pair=p) for p in SHORT)
    s = s[(s.season == "All year") & (s.period == "Main period")].rename(columns={"median": "median_"})
    total = s[(s.size_km == 10) & (s.measure == "total_diff_pct")].set_index(["region", "pair"])
    regions = ["Everywhere", *sorted(set(s.region) - {"Everywhere"})]
    every = s[s.region == "Everywhere"].set_index(["size_km", "pair", "measure"]).median_
    years = pd.concat(pd.read_csv(folder / f"{p}-years.csv").assign(pair=p) for p in SHORT)
    years = years[years.measure == "total_diff_pct"].set_index(["water_year", "region", "pair"])["median"]
    shown = {"Radar against HadUK-Grid, UK": ("Everywhere", "radar-haduk_grid"),
             "Radar against HadUK-Grid, West Scotland": ("West Scotland", "radar-haduk_grid"),
             "Radar against ERA5, Ireland": ("Ireland", "radar-era5"),
             "ERA5 against HadUK-Grid, UK": ("Everywhere", "era5-haduk_grid")}
    return {
        "short-regions": markdown(["Region", *SHORT.values()], [
            [r, *[spread(total.loc[(r, p)]) if (r, p) in total.index else "No data" for p in SHORT]]
            for r in regions]),
        "short-sizes": markdown(
            ["Square", *[f"{name}: {m}" for name in SHORT.values() for m in ("does not match", "correlation")]], [
                [f"{k} km", *[text for p in SHORT for text in (
                    f"{every[k, p, 'mismatch_pct']:.1f}%", f"{every[k, p, 'correlation']:.2f}")]]
                for k in (5, 10, 25, 50)]),
        "short-years": markdown(["October to September", *shown], [
            [f"{y} to {y + 1}", *[pct(years[(y, *k)]) for k in shown.values()]] for y in range(2006, 2016)]),
    }


def main(results: Path, check: bool) -> int:
    folder = results / "tables"
    folder.mkdir(exist_ok=True)
    stale = []
    for name, text in build(results).items():
        f = folder / f"{name}.md"
        if check:
            if not f.exists() or f.read_text() != text:
                stale.append(f.name)
        else:
            f.write_text(text)
    if stale:
        print("Out of date, run `uv run python -m ukrain.tables`:", ", ".join(stale))
    return len(stale)


if __name__ == "__main__":
    sys.exit(main(Path("results"), "--check" in sys.argv))

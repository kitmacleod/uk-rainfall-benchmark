"""Write the tables on the results page from results/*.csv, so that they cannot drift apart.

    uv run python -m ukrain.tables [--check]
"""
import sys
from pathlib import Path

import pandas as pd

NAMES = {"ceh_gear": "CEH-GEAR", "haduk_grid": "HadUK-Grid", "grad_gb": "GRaD-GB", "ceh_gear1hr": "CEH-GEAR1hr"}
SPLITS = [("All year", "All days"), *[(s, "All days") for s in ("Winter", "Spring", "Summer", "Autumn")],
          *[("All year", k) for k in ("Widespread", "Mixed", "Patchy")]]


def split_name(season: str, days: str) -> str:
    return season if days == "All days" else f"{days} rain"


def pct(v: float) -> str:
    return f"{v:+.1f}%".replace("-", "−")


def spread(r: pd.Series) -> str:
    return f"{pct(r.median_)} ({pct(r.tenth)} to {pct(r.ninetieth)})"


def markdown(header: list[str], rows: list[list[str]]) -> str:
    lines = [header, ["---"] * len(header), *rows]
    return "\n".join("| " + " | ".join(map(str, r)) + " |" for r in lines) + "\n"


def build(results: Path) -> dict[str, str]:
    s = pd.read_csv(results / "agreement-summary.csv").rename(columns={"median": "median_"})
    s = s[s.group == "Everywhere"].set_index(["step", "a", "b", "season", "days", "measure"]).sort_index()

    def get(step: str, a: str, b: str, split: tuple[str, str], measure: str) -> pd.Series:
        return s.loc[(step, a, b, *split, measure)]

    pairs = [("day", "haduk_grid", "ceh_gear"), ("day", "grad_gb", "ceh_gear"), ("day", "grad_gb", "haduk_grid")]
    year = SPLITS[0]
    overall = []
    for p in pairs:
        t = get(*p, year, "total_diff_pct")
        overall.append([f"{NAMES[p[1]]} against {NAMES[p[2]]}", pct(t.median_),
                        f"{pct(t.range_low)} to {pct(t.range_high)}", f"{pct(t.tenth)} to {pct(t.ninetieth)}",
                        f"{get(*p, year, 'mismatch_pct').median_:.1f}%",
                        f"{get(*p, year, 'correlation').median_:.3f}"])
    out = {"overall": markdown(["Products, daily", "Difference in total rain", "95% range for that",
                                "Middle 80% of catchments", "Rain that does not match", "Correlation"], overall)}
    for name, p in (("daily-haduk", pairs[0]), ("daily-grad", pairs[1])):
        out[name] = markdown(
            ["When", "Difference in total rain", "Rain that does not match", "Correlation"],
            [[split_name(*x), spread(get(*p, x, "total_diff_pct")), f"{get(*p, x, 'mismatch_pct').median_:.1f}%",
              f"{get(*p, x, 'correlation').median_:.3f}"] for x in SPLITS])
    h = ("hour", "grad_gb", "ceh_gear1hr")
    out["hourly"] = markdown(
        ["When", "Wet hours", "Rain per wet hour", "Heaviest hours", "Correlation"],
        [[split_name(*x), *[spread(get(*h, x, f"{m}_diff_pct")) for m in ("wet_hours_pct", "wet_intensity", "heaviest")],
          f"{get(*h, x, 'correlation').median_:.2f}"] for x in SPLITS])
    labels = pd.read_csv(results / "time-labels.csv")
    out["time-labels"] = markdown(["Check", "Setting", "Value"],
                                  [[r.check, r.setting.replace("-", "−"), f"{r.value:.3f}"] for r in labels.itertuples()])
    kinds = pd.read_csv(results / "rain-type-days.csv").set_index("season")
    out["rain-type-days"] = markdown(
        ["Season", *[f"{k}" for k in kinds]],
        [[x, *[f"{v:.0f}%" for v in kinds.loc[x]]] for x in ("Winter", "Spring", "Summer", "Autumn")])
    extra = pd.read_csv(results / "extra-rain.csv")
    size = extra[extra.split.str.startswith("Size")]
    out["day-size"] = markdown(
        ["Rain that day, mm", "GRaD-GB against CEH-GEAR", "Share of all rain", "Share of the extra rain"],
        [[r.value, pct(r.total_diff_pct), f"{r.share_of_rain_pct:.0f}%",
          f"{r.share_of_extra_pct:.0f}%".replace("-", "−")] for r in size.itertuples()])
    return out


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

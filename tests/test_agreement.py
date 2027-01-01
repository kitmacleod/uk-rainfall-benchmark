import numpy as np
import pandas as pd
import pytest

from ukrain import agreement, groups

GAUGES = ["27001", "27002", "27003", "28001"]


def hourly(seed=0, days=40):
    i = pd.date_range("2010-01-01", periods=24 * days, freq="h")
    r = np.random.default_rng(seed)
    return pd.DataFrame(r.gamma(0.2, 1, (len(i), 4)), index=i, columns=GAUGES)


def test_rain_day_starts_with_the_hour_labelled_ten():
    h = hourly() * 0
    h.loc["2010-01-02 10:00", "27001"] = 5
    h.loc["2010-01-03 09:00", "27001"] = 2
    h.loc["2010-01-03 10:00", "27001"] = 1
    d = agreement.to_days(h)
    assert d.loc["2010-01-02", "27001"] == 7
    assert d.loc["2010-01-03", "27001"] == 1


def test_a_missing_hour_makes_the_day_missing():
    h = hourly()
    h.loc["2010-01-05 12:00", "27001"] = np.nan
    d = agreement.to_days(h)
    assert np.isnan(d.loc["2010-01-05", "27001"]) and d.loc["2010-01-05", "27002"] >= 0


def test_compare_scores_known_differences():
    b = hourly()
    s = agreement.compare(b * 1.1, b, np.ones(b.shape, bool))
    assert s.total_diff_pct.to_numpy() == pytest.approx(10)
    assert s.correlation.to_numpy() == pytest.approx(1)
    assert s.mismatch_pct.to_numpy() == pytest.approx(100 * 0.1 / 2.1)


def test_compare_uses_only_shared_cells():
    b = hourly()
    a = b.copy()
    a.iloc[0, 0] = np.nan
    s = agreement.compare(a, b, np.ones(b.shape, bool))
    assert list(s.n) == [len(b) - 1, *[len(b)] * 3]
    assert s.total_diff_pct.to_numpy() == pytest.approx(0)


def test_every_hydrometric_area_has_one_region():
    areas = [a for run in groups.REGIONS.values() for a in run]
    assert len(areas) == len(set(areas))
    assert groups.region("101002") == "South-east England" and groups.region("54001") == "Midlands and Severn"


def test_rain_type_follows_the_share_of_wet_catchments():
    regions = pd.Series({g: groups.region(g) for g in GAUGES})
    d = pd.DataFrame([[5, 5, 5, 0], [5, 0, 0, 2], [5, 5, 0, np.nan]], columns=GAUGES, dtype=float)
    k = groups.rain_type(d, regions)
    assert list(k["North-east England"]) == ["Widespread", "Patchy", "Mixed"]
    assert list(k["Midlands and Severn"])[:2] == ["Dry", "Widespread"]
    assert pd.isna(k["Midlands and Severn"].iloc[2])


def test_small_groups_are_left_out_of_the_summary():
    info = pd.DataFrame({"region": "R", "area": "A", "height": "H"}, index=[str(i) for i in range(9)])
    s = pd.DataFrame({"gauge": info.index, "n": 99, "total_diff_pct": 1.0, "correlation": 1.0,
                      "mismatch_pct": 1.0, "step": "day", "a": "x", "b": "y", "season": "All year",
                      "days": "All days"})
    assert agreement.summarise(s, info, draws=5).empty


def test_extra_rain_shares_add_up():
    h = hourly(days=60)
    days = agreement.to_days(h).iloc[:-1]
    t = {"ceh_gear": days, "haduk_grid": days, "grad_gb": h * 1.1}
    info = pd.DataFrame({"region": [groups.region(g) for g in GAUGES]}, index=GAUGES)
    e = agreement.extra_rain(t, info)
    size = e[e.split.str.startswith("Size")]
    assert size.share_of_extra_pct.sum() == pytest.approx(100)
    assert size.total_diff_pct.dropna().to_numpy() == pytest.approx(10)

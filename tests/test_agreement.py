import numpy as np
import pandas as pd
import pytest
import shapely

from ukrain import agreement, era5, groups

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
    s = agreement.compare((b * 1.1).to_numpy(), b.to_numpy())
    assert s.total_diff_pct.to_numpy() == pytest.approx(10)
    assert s.correlation.to_numpy() == pytest.approx(1)
    assert s.mismatch_pct.to_numpy() == pytest.approx(100 * 0.1 / 2.1)


def test_compare_uses_only_shared_cells():
    b = hourly()
    a = b.copy()
    a.iloc[0, 0] = np.nan
    s = agreement.compare(a.to_numpy(), b.to_numpy())
    assert list(s.n) == [len(b) - 1, *[len(b)] * 3]
    assert s.total_diff_pct.to_numpy() == pytest.approx(0)


def test_every_hydrometric_area_has_one_region():
    areas = [a for run in groups.REGIONS.values() for a in run]
    assert len(areas) == len(set(areas))
    assert groups.region("101002") == "South-east England" and groups.region("54001") == "Midlands and Severn"


def test_rain_spread_follows_the_share_of_wet_catchments():
    regions = pd.Series({g: groups.region(g) for g in GAUGES})
    d = pd.DataFrame([[5, 5, 5, 0], [5, 0, 0, 2], [5, 5, 0, np.nan]], columns=GAUGES, dtype=float)
    k = groups.rain_spread(d, regions)
    assert list(k["North-east England"]) == ["Widespread", "Patchy", "Mixed"]
    assert list(k["Midlands and Severn"])[:2] == ["Dry", "Widespread"]
    assert pd.isna(k["Midlands and Severn"].iloc[2])


def test_small_groups_are_left_out_of_the_summary():
    info = pd.DataFrame({"region": "R", "area": "A", "height": "H"}, index=[str(i) for i in range(9)])
    s = pd.DataFrame({"gauge": info.index, "n": 99, "total_diff_pct": 1.0, "correlation": 1.0,
                      "mismatch_pct": 1.0, "step": "day", "a": "x", "b": "y", "season": "All year",
                      "days": "All days"})
    assert agreement.summarise(s, info, draws=5).empty


def test_extra_rain_adds_up_to_the_total_difference():
    h = hourly(days=60)
    days = agreement.to_days(h).iloc[:-1]
    d = {"ceh_gear": days, "haduk_grid": days, "grad_gb": days * 1.1, "era5": days * 0.9, "era5_land": days}
    info = pd.DataFrame({"region": [groups.region(g) for g in GAUGES]}, index=GAUGES)
    size = agreement.extra_rain(d, info).query("split.str.startswith('Size')", engine="python")
    assert size[size["product"] == "grad_gb"].points_of_total_pct.sum() == pytest.approx(10)
    assert size[size["product"] == "era5"].points_of_total_pct.sum() == pytest.approx(-10)


def test_hourly_scores_see_more_and_lighter_wet_hours():
    b = np.zeros((2000, 1))
    b[::10] = 2.0
    a = b / 2 + np.roll(b, 1, axis=0) / 2
    s = agreement.compare(a, b, hourly=True).iloc[0]
    assert s.total_diff_pct == pytest.approx(0)
    assert s.wet_hours_pct_diff_pct == pytest.approx(100)
    assert s.wet_intensity_diff_pct == pytest.approx(-50) and s.heaviest_diff_pct == pytest.approx(-50)


def test_rain_origin_uses_the_convective_share_on_wet_days():
    regions = pd.Series({g: "R" for g in GAUGES})
    total = pd.DataFrame(4.0, index=range(4), columns=GAUGES)
    convective = total.mul([0.1, 0.5, 0.9, 0.9], axis=0)
    daily = total.mul([1, 1, 1, 0.1], axis=0)
    k = groups.rain_origin(total, convective, daily, regions)["R"]
    assert list(k[:3]) == ["Mostly frontal", "Mixed origin", "Mostly convective"] and pd.isna(k[3])


def test_land_rain_is_taken_apart_from_midnight():
    hour = np.array([0, 1, 2, 3, 0, 1])
    total = np.array([[9.0], [1], [1], [4], [6], [2]])
    out = era5.hourly_from_land(total, hour)[:, 0]
    assert np.isnan(out[0]) and list(out[1:]) == [1, 0, 3, 2, 2]


def test_cell_weights_follow_area_and_skip_sea():
    shape = {"x": shapely.box(0.0, 50.0, 0.3, 50.1)}
    lat, lon = np.array([50.05, 49.95]), np.array([0.05, 0.15, 0.25])
    w = era5.cell_weights(shape, lat, lon, np.array([[True, True, False], [True, True, True]]))
    assert w[0] == pytest.approx([0.5, 0.5, 0, 0, 0, 0], abs=1e-6)


def test_range_of_median_widens_when_regions_differ():
    rng = np.random.default_rng(0)
    region = np.repeat(list("abcdef"), 20)
    alike = agreement._range_of_median(rng.normal(0, 1, 120), region, 500, rng)
    apart = agreement._range_of_median(rng.normal(0, 1, 120) + np.repeat(range(6), 20) * 3, region, 500, rng)
    assert alike[0] < 0.2 and alike[1] > -0.2
    assert apart[1] - apart[0] > 3 * (alike[1] - alike[0])

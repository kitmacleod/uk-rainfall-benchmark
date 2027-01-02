import numpy as np
import pandas as pd
import pytest
import xarray as xr

from ukrain import grid


def test_points_go_to_the_square_that_holds_them():
    square = grid.square_of([-200_000, -195_001, -195_000, 700_000], [-200_000] * 4)
    assert square.tolist() == [0, 0, 1, -1]


def test_gaps_do_not_count_towards_the_average():
    total, count = np.zeros((1, 2)), np.zeros((1, 2))
    rain = np.array([[2.0, 4.0, np.nan, 9.0]])
    grid.add_to_squares(rain, np.array([0, 0, 1, -1]), total, count)
    assert total.tolist() == [[6.0, 0.0]]
    assert count.tolist() == [[2.0, 0.0]]


def test_locked_years_are_refused():
    assert grid.water_year(2015)[-1] == grid.LAST_DAY
    with pytest.raises(ValueError, match="locked"):
        grid.water_year(2016)


def test_a_rain_day_is_the_hours_labelled_ten_to_nine():
    hours = pd.date_range("2010-01-01 01:00", periods=50, freq="h")
    rain = np.arange(1, 61, dtype="float32")[:, None]  # the value is hours since midnight on 1 January
    days = grid.rain_days(rain, hours, pd.date_range("2009-12-31", periods=3))
    assert np.isnan(days[0, 0])
    assert days[1, 0] == sum(range(10, 34))
    assert np.isnan(days[2, 0])


def test_each_square_takes_the_era5_cell_at_its_centre():
    lat, lon = np.arange(61, 49.4, -0.25), np.arange(-11, 2.6, 0.25)
    value = np.add.outer(lat * 1000, lon)[None]
    rain = xr.DataArray(value, {"valid_time": [0], "latitude": lat, "longitude": lon},
                        ["valid_time", "latitude", "longitude"])
    out = grid.era5_on_squares(rain)[0].reshape(len(grid.Y), len(grid.X))
    # The square centred on 402500, 302500 is at 52.620 N, 1.963 W.
    assert out[100, 120] == pytest.approx(52.5 * 1000 - 2, abs=0.01)

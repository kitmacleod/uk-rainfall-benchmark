from datetime import datetime

import numpy as np
import pandas as pd

from ukrain import radar
from ukrain.grid import X, Y


def test_a_rate_on_the_hour_belongs_to_the_hour_that_it_ends():
    one = np.ones((1, 1))
    rates = {datetime(2010, 1, 1, 9, 5): one, datetime(2010, 1, 1, 10, 0): one, datetime(2010, 1, 1, 10, 5): one}
    sums = radar.hour_sums(rates)
    assert {h.hour: int(v[1][0, 0]) for h, v in sums.items()} == {10: 2, 11: 1}


def test_cells_land_in_the_right_square():
    # One wet 5 km square in the south-west corner of the grid, in a radar grid that starts further out.
    rate = np.zeros((20, 20), "int16")
    east, north = X[0] - 2000 - 5000, Y[0] + 2000 + 10000  # centres of the north-west cell
    rate[10:15, 5:10] = 3 * 32
    squares = radar.to_squares(rate, east, north)
    assert squares[0, 0] == 3
    assert squares[1, 0] == 0
    assert squares[0, 1] == 0
    assert np.isnan(squares[-1, -1])


def test_midnight_is_joined_from_two_files(tmp_path):
    shape = len(Y), len(X)
    hours = pd.date_range("2010-01-02", periods=1, freq="h")
    for name, rates in (("a", 11), ("b", 1)):
        np.savez(tmp_path / f"{name}.npz", hours=hours.values.astype("datetime64[h]"),
                 total=np.full((1, *shape), 2.0 * rates, "float32"), count=np.full((1, *shape), rates, "int8"))
    rain = radar.join([tmp_path / "a.npz", tmp_path / "b.npz"], hours).rain
    assert (rain == 2).all()

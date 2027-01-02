import numpy as np
import pytest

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

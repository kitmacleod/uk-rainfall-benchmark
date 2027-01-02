import numpy as np

from ukrain import grid_scores as gs


def test_scores_from_added_years_match_scores_from_all_days():
    rng = np.random.default_rng(1)
    a, b = rng.gamma(0.5, 5, (2, 100, 3))
    a[4, 0] = np.nan
    got = gs.scores(gs.sums(a[:40], b[:40]) + gs.sums(a[40:], b[40:]))
    keep = np.isfinite(a[:, 0])
    x, y = a[keep, 0], b[keep, 0]
    assert np.isclose(got["correlation"][0], np.corrcoef(x, y)[0, 1])
    assert np.isclose(got["total_diff_pct"][0], 100 * (x.sum() / y.sum() - 1))
    assert np.isclose(got["mismatch_pct"][0], 100 * np.abs(x - y).sum() / (x + y).sum())


def test_wettest_run_of_days():
    rain = np.array([[0, 1], [5, 1], [6, np.nan], [0, 1], [9, 1]], dtype=float)
    most, when = gs.wettest(rain, 2)
    assert most[0] == 11 and when[0] == 1
    assert np.isnan(most[1]) and when[1] == -1  # half of its runs have a gap


def test_larger_squares_average_their_parts_and_need_most_of_them():
    rain = np.full((1, len(gs.Y) * len(gs.X)), np.nan).reshape(1, len(gs.Y), len(gs.X))
    rain[0, :2, :2] = [[1, 2], [3, 6]]
    rain[0, :2, 2:4] = [[1, np.nan], [np.nan, 1]]
    out = gs.to_blocks(rain.reshape(1, -1), 2)[0]
    assert out[0] == 3
    assert np.isnan(out[1])

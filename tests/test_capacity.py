import numpy as np
import pandas as pd

from propfarm.farm import capacity as C


def _profile():
    return pd.DataFrame({"half_spread_pts": [0.25, 0.3], "l1": [2.0, 2.0], "vol_1m": [1500.0, 500.0],
                         "sigma_1m": [6.0, 4.0], "mnq_vol_1m": [2000.0, 600.0]}, index=["09:30", "12:00"])


def test_book_walk():
    assert C.book_walk(0.1, 2) == 0.0
    assert C.book_walk(4, 2) == 0.125           # 2 at best, 2 one tick worse
    assert abs(C.book_walk(5, 2) - 0.2) < 1e-12  # 0+0+1+1+2 ticks over 5 = 0.8 tick


def test_cost_grows_with_size_and_never_below_half_spread():
    p = _profile().loc["09:30"]
    c = [C.cost_per_side(q, p) for q in (0.1, 1, 5, 25, 50)]
    assert c[0] == c[1] == 0.25                     # fits inside the best level (2 NQ): half spread only
    assert all(b > a for a, b in zip(c[1:], c[2:]))  # beyond it, cost rises with size


def test_ladder_has_both_mnq_views():
    lad = C.ladder(_profile())
    assert "09:30 own" in lad.columns and lad.loc["NQ x50", "09:30"] > lad.loc["NQ x1", "09:30"]
    assert np.isnan(lad.loc["NQ x1", "09:30 own"])  # own-book view only exists for MNQ


def test_extra_cost_overnight_gets_worst_bucket():
    p = _profile()
    t = pd.DataFrame({"entry_time": pd.to_datetime(["2025-07-07 13:31", "2025-07-07 03:00"], utc=True),
                      "exit_time": pd.to_datetime(["2025-07-07 13:45", "2025-07-07 04:00"], utc=True)})
    x = C.extra_cost_pts(t, p, q_nq=1, base_half_spread_pts=0.125)
    worst = max(C.cost_per_side(1, p.loc[b]) for b in p.index)
    assert abs(x.iloc[1] - (2 * worst - 0.25)) < 1e-12 and x.iloc[0] < x.iloc[1]


def test_limits_and_min_account():
    curve = pd.Series([0.1, 0.5, 1.2, 2.5], index=[1, 5, 10, 40])
    assert C.limits(2.0, curve) == {"keeps_half_up_to": 5, "vanishes_at": 40}
    assert C.min_account(np.full(100, 10.0)) == 0.0
    assert C.min_account(np.array([-100.0, 50.0]), horizon=50) > 100

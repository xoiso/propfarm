"""Timing tests for exploration studies (propfarm/lab/study.py): the grid, forward returns and IC must not leak."""
import numpy as np
import pandas as pd

from propfarm.lab.study import N_RTH, daily_ic, decile_trades, forward, grid, rolling_sum


def _days(n_days=30, seed=0, start="2025-07-07"):
    rng = np.random.default_rng(seed)
    idx = []
    for d in pd.bdate_range(start, periods=n_days):
        t0 = pd.Timestamp(d.date()).tz_localize("America/New_York") + pd.Timedelta(hours=9, minutes=30)
        idx.append(pd.date_range(t0, periods=N_RTH, freq="1min").tz_convert("UTC"))
    idx = idx[0].append(idx[1:])
    o = 20000 + np.cumsum(rng.normal(0, 2, len(idx)))
    return pd.Series(o, index=idx)


def test_grid_maps_et_open_to_column_zero_across_dst():
    s = pd.Series([1.0, 2.0], index=pd.DatetimeIndex(["2025-07-07 13:30", "2025-12-08 14:30"], tz="UTC"))
    g = grid(s)
    assert g.shape[1] == N_RTH and g.iloc[0, 0] == 1.0 and g.iloc[1, 0] == 2.0


def test_grid_drops_vault_days():
    s = _days(5, start="2025-08-28")
    g = grid(s, before="2025-09-01")
    assert all(d < pd.Timestamp("2025-09-01").date() for d in g.index)


def test_forward_enters_next_bar_open():
    o = pd.DataFrame([np.arange(N_RTH, dtype=float) ** 2])
    r = forward(o, 5)
    m = 10
    assert r.iloc[0, m] == (m + 6) ** 2 - (m + 1) ** 2
    assert np.isnan(r.iloc[0, N_RTH - 6])  # would need bar 390 -> outside RTH
    rd = forward(o, 5, delay=1)
    assert rd.iloc[0, m] == (m + 7) ** 2 - (m + 2) ** 2


def test_ic_finds_planted_future_but_not_past():
    og = grid(_days(40))
    fut = forward(og, 5)
    assert daily_ic(fut, fut).mean() > 0.99  # a feature equal to the future is perfectly predictive (sanity)
    own_bar = og.diff(axis=1)  # open[m] - open[m-1]: known by the end of bar m-1, i.e. the past
    ic = daily_ic(own_bar, fut)
    assert abs(ic.mean()) < 0.05


def test_rolling_sum_uses_only_past_columns():
    g = pd.DataFrame([np.arange(N_RTH, dtype=float)])
    rs = rolling_sum(g, 5)
    assert np.isnan(rs.iloc[0, 3]) and rs.iloc[0, 10] == sum(range(6, 11))


def test_decile_trades_sign():
    f = pd.DataFrame([[0.0] * 5 + [1.0, -1.0, 0.0]])
    r = pd.DataFrame([[0.0] * 5 + [2.0, -3.0, 9.0]])
    t = decile_trades(f, r, lo=-0.5, hi=0.5, sign=1.0)
    assert sorted(t.tolist()) == [2.0, 3.0]
    t = decile_trades(f, r, lo=-0.5, hi=0.5, sign=-1.0)
    assert sorted(t.tolist()) == [-3.0, -2.0]


def test_level_features_show_the_known_within_day_bias():
    """Documents the pilot's method flaw: a price-level feature on a pure random walk gets a strongly negative
    daily IC. If this ever stops being true the IC code changed - recheck the orderflow pilot correction."""
    rng = np.random.default_rng(3)
    rw = pd.DataFrame(np.cumsum(rng.normal(0, 3, (200, N_RTH)), axis=1))
    ic = daily_ic(rw.sub(rw[0], axis=0), forward(rw, 30)).mean()
    assert ic < -0.25
    assert abs(daily_ic(rw.diff(axis=1), forward(rw, 30)).mean()) < 0.03  # increments: no bias

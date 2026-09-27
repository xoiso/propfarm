"""Engine rules added 2026-09-27 after the batch-4 independent review. Every rule is checked in BOTH engines
(reference Python and compiled fast) so they cannot drift apart."""
from __future__ import annotations

import dataclasses

import numpy as np
import pandas as pd

from propfarm.costs import load_cost
from propfarm.engine.backtest import simulate
from propfarm.engine.fast import Market, simulate_fast

COST = load_cost("MNQ")


def _bars(rows, start):
    idx = pd.date_range(start, periods=len(rows), freq="1min", tz="UTC")
    o, h, l, c = zip(*rows)
    return pd.DataFrame({"open": o, "high": h, "low": l, "close": c, "volume": 100.0}, index=idx)


def _sig(t, **kw):
    return pd.DataFrame([kw], index=pd.DatetimeIndex([pd.Timestamp(t, tz="UTC")]))


def _both(m1, sig):
    return simulate(m1, sig, COST), simulate_fast(Market(m1), sig, COST)


def test_order_with_no_bar_left_in_its_own_session_never_fills():
    """A day with no cash session: a 09:31 order must not fill at the 18:00 reopen of the NEXT session."""
    a = _bars([(100, 100.5, 99.5, 100)] * 10, "2025-04-18 11:50")          # 07:50-07:59 ET, then nothing
    b = _bars([(90, 90.5, 89.5, 90)] * 10, "2025-04-20 22:00")             # Sunday 18:00 ET reopen
    m1 = pd.concat([a, b])
    sig = _sig("2025-04-18 13:31", direction=1, entry="market", stop=80.0, target=200.0)   # 09:31 ET
    for t in _both(m1, sig):
        assert t.empty


def test_limit_filled_beyond_its_stop_is_stopped_out_at_once():
    """Gap through both the limit level and the stop: live, the resting limit fills and is stopped at once."""
    m1 = _bars([(100, 100.25, 99.75, 100), (95, 95.25, 94.75, 95), (95, 95.25, 94.75, 95)], "2025-06-10 14:00")
    sig = _sig("2025-06-10 14:01", direction=1, entry="limit", entry_level=98.0, stop=97.0, target=110.0, valid_bars=5)
    for t in _both(m1, sig):
        assert len(t) == 1 and t.exit_reason.iloc[0] == "stop" and t.entry_price.iloc[0] == 95.0
        assert t.net_pnl.iloc[0] < 0


def test_limit_fill_bar_counts_its_target_only_if_the_bar_closes_beyond_it():
    """The high of the fill bar may have printed BEFORE the dip that filled the buy limit."""
    rows = [(101.5, 101.75, 99.5, 100.25),       # opens high (high first), dips to fill 100, closes below target
            (100.25, 100.5, 100.0, 100.25),
            (100.25, 101.5, 100.25, 101.5)]      # target 101 reached here
    m1 = _bars(rows, "2025-06-10 14:00")
    sig = _sig("2025-06-10 14:00", direction=1, entry="limit", entry_level=100.0, stop=98.0, target=101.0, valid_bars=5)
    for t in _both(m1, sig):
        assert t.exit_reason.iloc[0] == "target"
        assert t.exit_time.iloc[0] == pd.Timestamp("2025-06-10 14:02", tz="UTC")


def test_one_cancels_other_group_allows_only_the_first_fill():
    rows = [(100, 100.5, 99.5, 100),
            (100.5, 101.5, 100.5, 101.25),     # long stop-entry at 101 fills
            (101, 101, 99.75, 99.75),          # long stopped at 100
            (99.5, 99.5, 98.5, 98.75),         # short stop-entry at 99 would trigger here
            (98.75, 99, 98, 98)]
    m1 = _bars(rows, "2025-06-10 14:00")
    base = dict(entry="stop", valid_bars=10)
    two = pd.concat([_sig("2025-06-10 14:00", direction=1, entry_level=101.0, stop=100.0, target=1e9, **base),
                     _sig("2025-06-10 14:00", direction=-1, entry_level=99.0, stop=102.0, target=-1e9, **base)])
    for t in _both(m1, two):
        assert len(t) == 2                     # without a group both sides trade
    oco = two.assign(oco=[7, 7])
    for t in _both(m1, oco):
        assert len(t) == 1 and t.direction.iloc[0] == 1


def test_batch4_spec_freezes_the_strategy_module_source():
    from propfarm.lab.registry import FAMILIES
    f = FAMILIES["trend_dip"]
    assert f.deps and f.spec_hash() != dataclasses.replace(f, deps=()).spec_hash()


def test_nr_breakout_uses_full_cash_sessions_only():
    """Half-days must neither qualify the next day as 'narrow range' nor block real NR days afterwards."""
    from propfarm.data.sessions import ET
    from propfarm.lab.registry import FAMILIES, Context
    from tests.synth import make
    m1, d1 = make(days=160, seed=12)
    et = m1.index.tz_convert(ET)
    dates = sorted(set(et.normalize()))
    halfs = {dates[i] for i in range(20, 150, 9)}
    cut = np.isin(et.normalize(), list(halfs)) & (et.hour >= 13) & (et.hour < 17)
    m1 = m1[~cut]
    et = m1.index.tz_convert(ET)
    # brute force: full cash sessions (09:30 bar and a 16:00 bar), NR7 on them, trade day = next calendar trading day
    rth = (et.hour * 60 + et.minute >= 570) & (et.hour * 60 + et.minute < 960)
    day = et.normalize()
    full = []
    for dday in sorted(set(day[rth])):
        mins = set((et[day == dday].hour * 60 + et[day == dday].minute))
        if 570 in mins and 960 in mins:
            sel = rth & (day == dday)
            full.append((dday, m1.high[sel].max() - m1.low[sel].min()))
    rng = pd.Series([r for _, r in full], index=[d for d, _ in full])
    nr7 = rng[rng <= rng.rolling(7, min_periods=7).min()].index
    all_days = sorted(set(day[rth]))
    expect = set()
    for k, dday in enumerate(all_days):
        prior = [d for d in rng.index if d < dday]
        if prior and prior[-1] in nr7 and k > 0 and all_days[k - 1] == prior[-1]:   # only the very next session
            expect.add(dday.date())
    s = FAMILIES["nr_breakout"].signals(Context(m1, d1), {"n": 7, "inside": False, "or_min": 5, "trail": "none"})
    got = set(s.index.tz_convert(ET).date)
    assert len(expect) >= 10
    assert got <= expect and len(expect - got) <= 2   # a day may lack a tradeable opening range; never extra days


def test_nr_breakout_inside_variants_run():
    from propfarm.lab.registry import FAMILIES, Context
    from tests.synth import make
    m1, d1 = make(days=120, seed=13)
    f = FAMILIES["nr_breakout"]
    for p in f.variants():
        f.signals(Context(m1, d1), p)                  # every grid variant must run (inside=True crashed once)

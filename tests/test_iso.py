"""iso_levels (Iso's level method): swing definition, level rules, one trade per level, no unfinished bars."""
import numpy as np
import pandas as pd

from propfarm.strategies import iso


def test_zigzag_confirms_only_after_k_atr_reclaim_and_never_on_the_extreme_bar():
    h = np.array([10, 9, 8, 9.5, 11, 12, 11, 9.9, 9.0])
    l = h - 0.5
    a = np.full(len(h), 1.0)
    sw = iso.zigzag(h, l, a, k=2.0)
    # high 10 (bar 0) confirmed when a later low reaches 8 (bar 2: 7.5); low 7.5 (bar 2) when a later high reaches
    # 9.5 (bar 3: 9.5); high 12 (bar 5) when a later low reaches 10 (bar 7: 9.4)
    assert sw == [(1, 10.0, 0, 2), (-1, 7.5, 2, 3), (1, 12.0, 5, 7)]


def test_zigzag_no_confirmation_without_atr():
    h = np.array([10.0, 8, 12, 7, 13])
    assert iso.zigzag(h, h - 0.5, np.full(5, np.nan), k=1.0) == []


def _m1(prices, start="2025-03-03 14:30"):
    """1m bars from a list of 30m (open, high, low, close) tuples: each 30m bar = 30 identical-ish minutes."""
    rows, t = [], pd.Timestamp(start, tz="UTC")
    for o, h, l, c in prices:
        for m in range(30):
            rows.append((t, o if m == 0 else c, h, l, c))
            t += pd.Timedelta(minutes=1)
    return pd.DataFrame(rows, columns=["ts", "open", "high", "low", "close"]).set_index("ts")


def _path(touch_early: bool):
    """Swing low at 100, rally, stay away 20+ bars (or touch early), come back to 100.5, bounce."""
    p = [(110, 111, 109, 110)] * 16                      # ATR warm-up (range 2)
    p += [(110, 110, 100, 101)]                           # swing low 100
    p += [(101, 104, 101, 104), (104, 110, 104, 109)]     # reclaim -> confirmed
    away = [(109, 110, 108, 109)] * 24                    # swing highs at 110 = the liquidity target
    if touch_early:
        away[3] = (109, 109, 100.2, 108)                  # touches the level inside the 20 bars
    p += away
    p += [(108, 108, 100.3, 101.5)]                       # first return: touch (within 0.25 ATR of 100)
    p += [(101.5, 103, 101, 102.8)]                       # moving off: closes up, holds the level
    p += [(102.8, 104, 102.5, 103.5)] * 3
    return p


def test_respected_level_produces_one_long_setup():
    s = iso.signals(_m1(_path(False)), k=1.0, bias="none", min_rr=1.0)
    longs = s[s.direction == 1]
    assert len(longs) >= 1 and longs["oco"].nunique() == 1          # one level -> one OCO group
    r = longs.iloc[0]
    assert r.entry == "stop" and r.stop < 100 <= r.entry_level and r.target > r.entry_level
    assert (r.target - r.entry_level) >= (r.entry_level - r.stop)   # his minimum R:R


def test_level_touched_before_20_bars_is_not_traded_unless_rule_ablated():
    s = iso.signals(_m1(_path(True)), k=1.0, bias="none", min_rr=1.0)
    at_100 = lambda x: x[(x.direction == 1) & (x.stop > 99) & (x.stop < 100)]   # longs stopped under the 100 level
    assert len(at_100(s)) == 0
    s0 = iso.signals(_m1(_path(True)), k=1.0, bias="none", min_rr=1.0, respect=0)   # ablation: rule removed
    assert len(at_100(s0)) >= 1


def test_unfinished_last_bar_is_not_used():
    m1 = _m1(_path(False))
    cut = m1.iloc[:-10]                                      # last 30m bar only 20 minutes old
    b = iso.bars(cut, "30min")
    assert b["close_t"].iloc[-1] <= cut.index[-1] + pd.Timedelta(minutes=1)


def test_mirror_symmetry():
    m1 = _m1(_path(False))
    neg = m1.copy()
    neg["open"], neg["close"] = 1000 - m1["open"], 1000 - m1["close"]
    neg["high"], neg["low"] = 1000 - m1["low"], 1000 - m1["high"]
    a = iso.signals(m1, k=1.0, bias="none", min_rr=1.0)
    b = iso.signals(neg, k=1.0, bias="none", min_rr=1.0)
    assert len(a) == len(b) and (a.direction.to_numpy() == -b.direction.to_numpy()).all()

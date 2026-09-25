"""Sweep & reclaim - v1 mechanical translation of Iso's discretionary rules (see memory notes, 2026-09-19).

Hypothesis: stops rest just beyond obvious swing points. When price runs those stops ("sweep") and
immediately closes back inside ("reclaim"), the move was liquidity-driven, not a real breakdown, and
tends to reverse. Trading it in the direction of the higher-timeframe structure should add edge.

Long setup (short is the mirror):
  1. Bias (1h): the latest confirmed 1h swing low is HIGHER than the one before ("new lows respecting older lows").
  2. Level (15m): the latest confirmed 15m swing low.
  3. Sweep + reclaim (15m): within the last `sweep_bars` bars price traded BELOW the level, and this bar
     closes back ABOVE level + reclaim_atr * ATR (first such close only).
  4. Entry: stop order 1 tick above this bar's high ("break of the prior bar's high"), valid for one 15m bar.
  5. Stop: 1 tick below the sweep low. Target: target_r x risk. Everything flat by 16:50 ET.
No lookahead: swing points are only known `pivot_k` bars after they print; 1h bars are only used once closed.
"""
from __future__ import annotations

import itertools

import numpy as np
import pandas as pd

from ..data.sessions import ET

TICK = 0.25
DEFAULT_GRID = {
    "pivot_k": [2, 3],
    "reclaim_atr": [0.0, 0.25],
    "target_r": [1.0, 1.5, 2.0],
    "use_bias": [True, False],
    "session": ["all", "ny"],
}


def grid(g: dict = DEFAULT_GRID) -> list[dict]:
    keys = list(g)
    return [dict(zip(keys, v)) for v in itertools.product(*g.values())]


def atr(df: pd.DataFrame, n: int = 14) -> pd.Series:
    pc = df["close"].shift()
    tr = pd.concat([df["high"] - df["low"], (df["high"] - pc).abs(), (df["low"] - pc).abs()], axis=1).max(axis=1)
    return tr.rolling(n, min_periods=n).mean()


def confirmed_pivots(s: pd.Series, k: int, kind: str) -> pd.Series:
    """Series of the most recent swing level KNOWN at each bar (pivot at j becomes known at j+k)."""
    win = s.rolling(2 * k + 1, center=True)
    ext = win.min() if kind == "low" else win.max()
    is_piv = (s == ext)
    level = s.where(is_piv)
    return level.shift(k).ffill()  # shift: only visible k bars later


def prev_distinct(level: pd.Series) -> pd.Series:
    """The swing level that was current before the latest change."""
    changed = level.ne(level.shift()) & level.notna()
    prev = level.shift().where(changed)
    return prev.ffill()


def bias_1h(h1: pd.DataFrame, k: int) -> pd.DataFrame:
    """+1 bullish (higher swing low), -1 bearish (lower swing high), 0 otherwise; indexed by 1h CLOSE time."""
    lo = confirmed_pivots(h1["low"], k, "low")
    hi = confirmed_pivots(h1["high"], k, "high")
    bull = lo > prev_distinct(lo)
    bear = hi < prev_distinct(hi)
    b = pd.Series(0, index=h1.index)
    b[bull & ~bear] = 1
    b[bear & ~bull] = -1
    b.index = b.index + pd.Timedelta(hours=1)
    return b.rename("bias").to_frame()


def signals(m15: pd.DataFrame, h1: pd.DataFrame, pivot_k: int = 2, reclaim_atr: float = 0.0,
            target_r: float = 1.5, use_bias: bool = True, session: str = "all", sweep_bars: int = 3,
            min_risk_atr: float = 0.3, max_risk_atr: float = 3.0) -> pd.DataFrame:
    df = m15.copy()
    df["atr"] = atr(df)
    close_t = df.index + pd.Timedelta(minutes=15)
    out = []
    bias = bias_1h(h1, pivot_k)
    b = pd.merge_asof(pd.DataFrame(index=close_t), bias, left_index=True, right_index=True)["bias"].fillna(0).to_numpy()
    et = close_t.tz_convert(ET)
    hour = et.hour + et.minute / 60
    in_session = np.ones(len(df), bool) if session == "all" else ((hour >= 8) & (hour <= 15.5))
    for d, kind in ((1, "low"), (-1, "high")):
        lvl = confirmed_pivots(df[kind], pivot_k, kind).shift(1)  # level known BEFORE this bar
        if d == 1:
            ext = df["low"].rolling(sweep_bars).min()
            swept = ext < lvl
            thresh = lvl + reclaim_atr * df["atr"]
            reclaim = df["close"] > thresh
        else:
            ext = df["high"].rolling(sweep_bars).max()
            swept = ext > lvl
            thresh = lvl - reclaim_atr * df["atr"]
            reclaim = df["close"] < thresh
        first = reclaim & ~reclaim.shift(1, fill_value=False)
        cond = (swept & first & in_session).to_numpy().copy()
        if use_bias:
            cond &= (b == d)
        for i in np.flatnonzero(cond):
            row = df.iloc[i]
            a = row["atr"]
            if not np.isfinite(a) or a <= 0:
                continue
            entry = row["high"] + TICK if d == 1 else row["low"] - TICK
            stop = ext.iloc[i] - TICK if d == 1 else ext.iloc[i] + TICK
            risk = (entry - stop) * d
            if not (min_risk_atr * a <= risk <= max_risk_atr * a):
                continue
            raw_tgt = entry + d * target_r * risk
            tgt = np.floor(raw_tgt / TICK) * TICK if d == 1 else np.ceil(raw_tgt / TICK) * TICK  # on a tick, never better
            out.append({"time": close_t[i], "direction": d, "entry": "stop", "entry_level": entry,
                        "stop": stop, "target": tgt})
    if not out:
        return pd.DataFrame(columns=["direction", "entry", "entry_level", "stop", "target"], index=pd.DatetimeIndex([], tz="UTC", name="time"))
    return pd.DataFrame(out).set_index("time").sort_index()

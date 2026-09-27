"""Shared per-day market features for session-based strategy families (all times US/Eastern).

Everything a signal uses is known at the time the signal is placed: daily volatility comes from prior closes,
reference prices come from bars that have already opened/closed.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd

from ..data.sessions import ET, trading_day

TICK = 0.25


def rnd(x, up: bool):
    """Round to tick; `up` for prices that should never be better than intended (short entries, long stops...)."""
    return (np.ceil if up else np.floor)(np.asarray(x, dtype=float) / TICK) * TICK


def asof_before(series: pd.Series, days: pd.Index) -> pd.Series:
    """Value of `series` at the last index strictly before each day (no same-day information)."""
    s = series.dropna().sort_index()
    pos = s.index.searchsorted(pd.DatetimeIndex(days), side="left") - 1
    vals = np.where(pos >= 0, s.to_numpy()[np.clip(pos, 0, None)] if len(s) else np.nan, np.nan)
    return pd.Series(vals, index=days, dtype=float)


class Days:
    """Per-trading-day lookups on a 1m bar series."""

    def __init__(self, m1: pd.DataFrame, d1: pd.DataFrame, vol_lookback: int = 20):
        self.m1 = m1
        self.idx = m1.index
        self.o = m1["open"].to_numpy(float)
        self.h = m1["high"].to_numpy(float)
        self.l = m1["low"].to_numpy(float)
        self.c = m1["close"].to_numpy(float)
        self.v = m1["volume"].to_numpy(float) if "volume" in m1 else np.ones(len(m1))
        td = pd.Index(trading_day(self.idx))
        # trading days that have a regular (09:30 ET) session bar
        self.days = pd.Index(sorted(set(td))).tz_localize(None) if getattr(td, "tz", None) else pd.Index(sorted(set(td)))
        close = d1["close"].copy()
        close.index = close.index.tz_localize(None) if close.index.tz is not None else close.index
        lr = np.log(close).diff()
        sig = lr.rolling(vol_lookback).std()                               # uses closes up to and incl. that row
        pct = sig.rolling(250, min_periods=60).apply(lambda w: (w[:-1] < w[-1]).mean() if len(w) > 1 else np.nan, raw=True)
        # AS-OF: each trading day sees only daily rows strictly BEFORE it (the last completed session).
        self.sigma = asof_before(sig, self.days)                           # daily sigma, fraction
        self.sig_pct = asof_before(pct, self.days)                         # percentile vs last year
        self.prev_settle = asof_before(close, self.days)

    @lru_cache(maxsize=64)
    def ts(self, clock: str) -> pd.DatetimeIndex:
        """UTC timestamps of `clock` (HH:MM ET) inside each trading day's Globex session. The CME day D runs from
        18:00 ET on the evening BEFORE D, so clocks from 18:00 land on the previous calendar evening."""
        hh, mm = map(int, clock.split(":"))
        back = pd.Timedelta(days=1) if hh >= 18 else pd.Timedelta(0)
        local = pd.DatetimeIndex(self.days) - back + pd.Timedelta(hours=hh, minutes=mm)
        return local.tz_localize(ET, ambiguous="NaT", nonexistent="NaT").tz_convert("UTC")

    @lru_cache(maxsize=64)
    def pos(self, clock: str) -> np.ndarray:
        """Index of the first 1m bar at/after `clock` on each day; -1 if that bar isn't on the same day."""
        t = self.ts(clock)
        p = self.idx.searchsorted(t, side="left")
        ok = (p < len(self.idx))
        ok[ok] &= (self.idx[p[ok]] - t[ok]) < pd.Timedelta(minutes=5)
        return np.where(ok, p, -1)

    def close_before(self, clock: str) -> np.ndarray:
        """Close of the last 1m bar that ENDED by `clock` (bar at clock-1min), same day; NaN if missing.
        This is the latest price a decision at `clock` can use."""
        p = self.pos(clock)
        q = p - 1
        ok = (p > 0)
        ok[ok] &= (self.idx[p[ok]] - self.idx[q[ok]]) <= pd.Timedelta(minutes=5)
        return np.where(ok, self.c[np.clip(q, 0, None)], np.nan)

    def open_at(self, clock: str) -> np.ndarray:
        p = self.pos(clock)
        return np.where(p >= 0, self.o[np.clip(p, 0, None)], np.nan)

    @lru_cache(maxsize=64)
    def range_between(self, start: str, end: str) -> tuple[np.ndarray, np.ndarray]:
        """High/low of bars in [start, end) each day (end bar itself not required to exist)."""
        a = self.pos(start)
        b = self.idx.searchsorted(self.ts(end), side="left")
        hi = np.full(len(a), np.nan)
        lo = np.full(len(a), np.nan)
        for k, (i, j) in enumerate(zip(a, b)):
            if i >= 0 and j > i:
                hi[k] = self.h[i:j].max()
                lo[k] = self.l[i:j].min()
        return hi, lo

    def prev_cash_close(self) -> np.ndarray:
        """Last price before 16:00 ET on the previous trading day."""
        p = self.close_before("16:00")
        return np.r_[np.nan, p[:-1]]


def clock_add(clock: str, minutes: int) -> str:
    h, m = map(int, clock.split(":"))
    t = h * 60 + m + minutes
    return f"{t // 60:02d}:{t % 60:02d}"


def minutes_between(a: str, b: str) -> int:
    ha, ma = map(int, a.split(":"))
    hb, mb = map(int, b.split(":"))
    return (hb * 60 + mb) - (ha * 60 + ma)


def frame(rows: list[dict]) -> pd.DataFrame:
    cols = ["direction", "entry", "entry_level", "stop", "target", "valid_bars", "trail", "exit_time", "max_hold", "oco"]
    if not rows:
        return pd.DataFrame(columns=cols, index=pd.DatetimeIndex([], tz="UTC", name="time"))
    df = pd.DataFrame(rows).set_index("time").sort_index()
    for ccol in cols:
        if ccol not in df:
            df[ccol] = np.nan
    return df[cols]

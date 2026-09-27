"""Batch 4 (designed 2026-09-27, before any test on the 2010-2025 MNQX history): WITH-TREND families built on the
lessons of batches 1-3 - fading NQ lost money, going with the move was weakly positive, costs kill small edges
(favour bigger moves per trade), and Lucid's trailing drawdown punishes streaky equity (favour better entries /
higher win rates). All Lucid-legal (exit by 15:55, engine flat at 16:44). Decisions use only closed bars
(Days.close_before) and daily rows of completed sessions (as-of the prior session).
Volatility unit sigma_pts = prior 20-day realized daily volatility x prior settle, in index points.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .common import TICK, Days, asof_before, frame, minutes_between, rnd

FAR = 1e9


def _sig_pts(days: Days) -> np.ndarray:
    return (days.sigma * days.prev_settle).to_numpy()


def _daily_close(d1: pd.DataFrame) -> pd.Series:
    c = d1["close"].copy()
    c.index = c.index.tz_localize(None) if c.index.tz is not None else c.index
    return c


def _trend(days: Days, d1: pd.DataFrame, n: int, how: str = "ma") -> np.ndarray:
    """Sign of the daily trend as of the PRIOR session: close vs its n-day SMA ('ma') or the n-day return ('ret')."""
    c = _daily_close(d1)
    x = c / c.rolling(n, min_periods=n).mean() - 1 if how == "ma" else c / c.shift(n) - 1
    return np.sign(asof_before(x, days.days).to_numpy())


# --------------------------------------------------------------------------------------------------------------
class TrendPullback:
    """First-hour trend, pullback entry. Hypothesis: when the first hour moves decisively (09:30 open -> 10:30 beyond
    k x sigma), the day's order-flow imbalance tends to persist into the afternoon (trend days). Instead of chasing
    the extreme, a limit order at a partial retracement of the first-hour move joins the trend at a better price,
    which should raise the win rate. Counter-view: a deep retracement means the move failed.
    Rules: m = last price at 10:30 - 09:30 open. If |m| >= k x sigma_pts: limit order WITH the move at
    open + (1 - retrace) x m, live 10:30-13:00. Stop: open = the move fully reversed (1 tick beyond the 09:30 open) |
    sig = 0.35 x sigma_pts beyond the entry. Exit: 15:55, or trail = trailing stop at the initial risk (plus 15:55)."""
    name = "trend_pullback"
    GRID = {"k": [0.25, 0.4, 0.6], "retrace": [0.382, 0.5, 0.618], "stop": ["open", "sig"], "exit": ["15:55", "trail"]}

    @staticmethod
    def signals(days: Days, k=0.4, retrace=0.5, stop="open", exit="15:55"):
        o = days.open_at("09:30")
        p = days.close_before("10:30")
        sp = _sig_pts(days)
        m = p - o
        ok = np.isfinite(m) & np.isfinite(sp) & (np.abs(m) >= k * sp) & (m != 0)
        t_in, t_out = days.ts("10:30"), days.ts("15:55")
        valid = minutes_between("10:30", "13:00")
        rows = []
        for i in np.flatnonzero(ok):
            d = int(np.sign(m[i]))
            lvl = float(rnd(o[i] + (1 - retrace) * m[i], up=(d == 1)))        # limit: never a better price than planned
            st = o[i] - d * TICK if stop == "open" else lvl - d * 0.35 * sp[i]
            st = float(rnd(st, up=(d == -1)))
            risk = (lvl - st) * d
            if risk < 4 * TICK:
                continue
            rows.append({"time": t_in[i], "direction": d, "entry": "limit", "entry_level": lvl, "stop": st,
                         "target": FAR * d, "valid_bars": valid, "trail": risk if exit == "trail" else 0.0,
                         "exit_time": t_out[i]})
        return frame(rows)


# --------------------------------------------------------------------------------------------------------------
class NarrowRangeBreakout:
    """Opening-range breakout after volatility compression (Crabel 1990, 'Day Trading with Short Term Price Patterns
    and Opening Range Breakout'). Hypothesis: volatility clusters and mean-reverts; after an unusually narrow session
    (the narrowest cash-session range of the last n, optionally also an inside day) the next session tends to expand,
    and the first break of its opening range catches the expansion. Unlike plain ORB (failed 2026-09-26), it trades
    only after compression - fewer trades, bigger moves.
    Rules: only FULL cash sessions count (a 09:30 open and a 16:00 bar - holiday half-days and Globex-only days are
    skipped). The last full session before today had the smallest 09:30-16:00 range of the last n full sessions
    (NR4 / NR7); inside = it also lay within the range of the full session before it. Opening range = 09:30 to
    09:30 + or_min. Only the session right after the narrow one is traded (one flag never qualifies several days,
    e.g. across a holiday stretch). Stop orders 1 tick beyond each side, live until 12:00, ONE trade per day (the first side to
    trigger cancels the other); stop 1 tick beyond the other side; exit 15:55, optional trailing stop at the initial
    risk (trail = r1)."""
    name = "nr_breakout"
    GRID = {"n": [4, 7], "inside": [False, True], "or_min": [5, 15, 30], "trail": ["none", "r1"]}

    @staticmethod
    def signals(days: Days, n=7, inside=False, or_min=15, trail="none"):
        hi_d, lo_d = days.range_between("09:30", "16:00")
        full = np.isfinite(days.open_at("09:30")) & np.isfinite(days.close_before("16:00")) & np.isfinite(hi_d - lo_d)
        g = np.flatnonzero(full)                                              # full cash sessions, in order
        r = pd.Series((hi_d - lo_d)[g])
        flag = (r <= r.rolling(n, min_periods=n).min()).to_numpy().copy()     # narrowest of the last n full sessions
        if inside:
            h, l = hi_d[g], lo_d[g]
            flag = flag & np.r_[False, (h[1:] <= h[:-1]) & (l[1:] >= l[:-1])]  # inside the previous FULL session
        pos = np.arange(len(full))
        j = np.searchsorted(g, pos, side="left") - 1                          # last full session strictly before
        jj = np.clip(j, 0, None)
        ok = (j >= 0) & (flag[jj] if len(flag) else False) & (g[jj] + 1 == pos if len(g) else False)  # next session only
        end = f"{9 + (30 + or_min) // 60:02d}:{(30 + or_min) % 60:02d}"
        hi, lo = days.range_between("09:30", end)
        ok &= np.isfinite(hi) & np.isfinite(lo) & (hi - lo >= 4 * TICK)
        t_end, t_exit = days.ts(end), days.ts("15:55")
        valid = minutes_between(end, "12:00")
        rows = []
        for i in np.flatnonzero(ok):
            for d in (1, -1):
                lvl = float(rnd(hi[i] + TICK, up=True)) if d == 1 else float(rnd(lo[i] - TICK, up=False))
                st = float(rnd(lo[i] - TICK, up=False)) if d == 1 else float(rnd(hi[i] + TICK, up=True))
                risk = (lvl - st) * d
                rows.append({"time": t_end[i], "direction": d, "entry": "stop", "entry_level": lvl, "stop": st,
                             "target": FAR * d, "valid_bars": valid, "trail": risk if trail == "r1" else 0.0,
                             "exit_time": t_exit[i], "oco": i})
        return frame(rows)


# --------------------------------------------------------------------------------------------------------------
class TrendDip:
    """Buy dips in an uptrend, sell rips in a downtrend (intraday execution of a daily-trend pullback).
    Hypothesis: the daily trend reflects persistent flows; intraday moves AGAINST it are mostly liquidity-driven and
    partly revert, while moves with it continue - so fade intraday extremes only in the trend's direction.
    CONTAMINATION NOTE: the long-only profit of iv_walls v2 (buying the lower band, 2021-2025 test windows) motivated
    this family; its 2021-2025 test windows are therefore not independent evidence - the 2012-2021 windows are.
    Rules: trend = sign(prior close vs its n-day SMA). Band = prior settle -/+ z x sigma_pts. Uptrend: limit buy at the
    lower band; downtrend: limit sell at the upper band; live 09:31-15:00. Stop stop_sig x sigma_pts beyond the
    entry. Target: settle = back to the prior settle | none. Exit 15:55. (n = 0, ablation only: no trend filter,
    both bands.)"""
    name = "trend_dip"
    GRID = {"n": [20, 50, 100], "z": [0.5, 0.75, 1.0], "stop_sig": [0.5, 1.0], "target": ["settle", "none"]}

    @staticmethod
    def signals(days: Days, d1: pd.DataFrame, n=50, z=0.75, stop_sig=0.5, target="settle"):
        sp, ps = _sig_pts(days), days.prev_settle.to_numpy()
        tr = np.ones(len(sp)) * 2 if n == 0 else _trend(days, d1, n, "ma")    # 2 = both sides (ablation)
        ok = np.isfinite(sp) & np.isfinite(ps) & np.isfinite(tr) & (tr != 0)
        t_in, t_out = days.ts("09:31"), days.ts("15:55")
        valid = minutes_between("09:31", "15:00")
        rows = []
        for i in np.flatnonzero(ok):
            for d in ((1, -1) if tr[i] == 2 else (int(tr[i]),)):
                lvl = float(rnd(ps[i] - d * z * sp[i], up=(d == 1)))               # limit: never better than planned
                st = float(rnd(lvl - d * stop_sig * sp[i], up=(d == -1)))
                tgt = float(rnd(ps[i], up=(d == -1))) if target == "settle" else FAR * d
                rows.append({"time": t_in[i], "direction": d, "entry": "limit", "entry_level": lvl, "stop": st,
                             "target": tgt, "valid_bars": valid, "exit_time": t_out[i]})
        return frame(rows)


# --------------------------------------------------------------------------------------------------------------
class TrendDay:
    """Time-series momentum as day trades (Moskowitz, Ooi & Pedersen 2012, 'Time series momentum', JFE), adapted to a
    flat-every-night prop account. Hypothesis: futures returns are positively autocorrelated over weeks to months;
    holding the trend direction during the cash session - only on days whose opening move agrees with the trend -
    keeps the with-trend exposure while meeting the 16:45 flat rule.
    Rules: trend = sign of the n-day return of daily closes (as of the prior session). At `entry` (10:00 | 10:30), if
    the move since the 09:30 open agrees with the trend (confirm = agree) - or always (confirm = none) - go with the
    trend (market). Stop stop_sig x sigma_pts; optional trailing stop at the initial risk; exit 15:55."""
    name = "trend_day"
    GRID = {"n": [20, 60, 120], "entry": ["10:00", "10:30"], "confirm": ["agree", "none"], "stop_sig": [0.35, 0.7],
            "trail": ["none", "r1"]}

    @staticmethod
    def signals(days: Days, d1: pd.DataFrame, n=60, entry="10:00", confirm="agree", stop_sig=0.35, trail="none"):
        tr = _trend(days, d1, n, "ret")
        o, pe, sp = days.open_at("09:30"), days.close_before(entry), _sig_pts(days)
        ok = np.isfinite(tr) & (tr != 0) & np.isfinite(pe) & np.isfinite(o) & np.isfinite(sp)
        if confirm == "agree":
            ok &= np.sign(pe - o) == tr
        t_in, t_out = days.ts(entry), days.ts("15:55")
        rows = []
        for i in np.flatnonzero(ok):
            d = int(tr[i])
            st = float(rnd(pe[i] - d * stop_sig * sp[i], up=(d == -1)))
            rows.append({"time": t_in[i], "direction": d, "entry": "market", "stop": st, "target": FAR * d,
                         "trail": stop_sig * sp[i] if trail == "r1" else 0.0, "exit_time": t_out[i]})
        return frame(rows)

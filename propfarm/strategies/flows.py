"""Batch 3 (designed 2026-09-26, before any test): flow / calendar / intraday-structure families from published
research, all Lucid-legal (flat by 16:44 ET; overnight means the Globex evening session 18:00 -> 09:30, which is
inside one Lucid session). Every decision uses only bars that CLOSED by the decision time (Days.close_before) and
daily rows of completed sessions (Days.sigma / prev_settle are as-of the prior session).
Volatility unit sigma_pts = prior 20-day realized daily volatility x prior settle, in index points.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd

from .common import TICK, Days, clock_add, frame, rnd

FAR = 1e9


def _sig_pts(days: Days) -> np.ndarray:
    return (days.sigma * days.prev_settle).to_numpy()


def _prev(a: np.ndarray) -> np.ndarray:
    """Value on the previous trading day (causal shift)."""
    return np.r_[np.nan, np.asarray(a, float)[:-1]]


def _vol_ok(days: Days, vol: str) -> np.ndarray:
    if vol == "none":
        return np.ones(len(days.days), bool)
    return ~(days.sig_pct.to_numpy() > 0.8)  # skip_high; unknown percentile -> allowed


def _long_rows(days: Days, ok: np.ndarray, entry: str, exit: str, stop_sig: float) -> list[dict]:
    pe = days.close_before(entry)                  # last price known at the decision
    sp = _sig_pts(days)
    ok = ok & np.isfinite(pe) & np.isfinite(sp)
    t_in, t_out = days.ts(entry), days.ts(exit)
    return [{"time": t_in[k], "direction": 1, "entry": "market", "stop": float(rnd(pe[k] - stop_sig * sp[k], up=False)),
             "target": FAR, "exit_time": t_out[k]} for k in np.flatnonzero(ok)]


# --------------------------------------------------------------------------------------------------------------
class OvernightDrift:
    """Overnight drift after end-of-day selling (Boyarchenko, Larsen & Whelan 2023, 'The Overnight Drift', RFS).
    Hypothesis: dealers who absorb end-of-day selling pressure demand compensation, so US index futures earn much of
    their return overnight, concentrated around the European open (~02:00-03:00 ET), and more so after the cash
    session closed weak. Long only (a risk premium, not a directional forecast).
    Conditions: (prior cash session closed weak, `cond`) + (overnight time window). No unconditional variant in the
    grid: the claim under test is that the weak-close condition adds to a plain time-of-day premium (the ablation
    measures the unconditional version).
    cond: down_close = prior 09:30->16:00 return < 0 | down_last_hour = prior 15:00->16:00 return < 0 |
    down_big = prior 09:30->16:00 return < -0.5 sigma. Rules: buy at `entry` (market), exit at `exit` (before the
    cash open). Catastrophe stop `stop` x sigma_pts below the entry price."""
    name = "overnight_drift"
    GRID = {"entry": ["18:05", "21:00", "01:00"], "exit": ["03:30", "08:00", "09:25"],
            "cond": ["down_close", "down_last_hour", "down_big"], "stop": [1.0, 3.0]}

    @staticmethod
    def signals(days: Days, entry="18:05", exit="09:25", cond="down_close", stop=1.0):
        o930 = _prev(days.open_at("09:30"))
        c1500 = _prev(days.close_before("15:00"))
        c1600 = _prev(days.close_before("16:00"))
        r_day = c1600 / o930 - 1
        if cond == "always":                       # ablation only
            ok = np.isfinite(r_day)
        elif cond == "down_close":
            ok = r_day < 0
        elif cond == "down_last_hour":
            ok = (c1600 / c1500 - 1) < 0
        elif cond == "down_big":
            ok = r_day < -0.5 * days.sigma.to_numpy()
        else:
            raise ValueError(cond)
        return frame(_long_rows(days, ok, entry, exit, stop))


# --------------------------------------------------------------------------------------------------------------
def _tom_offsets(days: Days) -> tuple[np.ndarray, np.ndarray]:
    """Business-day position of each trading day in its month (Mon-Fri calendar, known in advance):
    from_start = 1 for the first business day of the month; to_end = -1 for the last business day."""
    d = np.array(pd.DatetimeIndex(days.days).values, dtype="datetime64[D]")
    m = d.astype("datetime64[M]")
    from_start = np.busday_count(m.astype("datetime64[D]"), d) + 1
    to_end = -np.busday_count(d, (m + 1).astype("datetime64[D]"))
    return from_start, to_end


class TurnOfMonth:
    """Turn-of-the-month effect (Lakonishok & Smidt 1988; McConnell & Xu 2008, 'Equity returns at the turn of the
    month'). Hypothesis: month-end / month-start cash flows (payroll, pension and fund contributions, rebalancing) are
    invested at the turn of the month, so index returns concentrate from the last trading day of a month through the
    first few days of the next. Long only. Window days are counted on a Mon-Fri business-day calendar (known in
    advance); in the few months where the last/first business day is an exchange holiday or half-day, that slot
    trades what the session offers (or nothing) rather than shifting to the nearest full session.
    Rules: on each window day buy at the session start and exit at its end - session: full = 18:05 prior evening ->
    16:40 | night = 18:05 -> 09:25 | rth = 09:31 -> 15:59. Catastrophe stop `stop` x sigma_pts."""
    name = "turn_of_month"
    GRID = {"window": ["-1,+3", "-2,+3", "-1,+1"], "session": ["full", "night", "rth"], "stop": [1.0, 2.0]}
    SESSIONS = {"full": ("18:05", "16:40"), "night": ("18:05", "09:25"), "rth": ("09:31", "15:59")}

    @staticmethod
    def signals(days: Days, window="-1,+3", session="full", stop=1.0):
        fs, te = _tom_offsets(days)
        if window == "all":                        # ablation only: every day
            ok = np.ones(len(fs), bool)
        else:
            a, b = (int(x) for x in window.split(","))
            ok = (te >= a) | (fs <= b)
        entry, exit = TurnOfMonth.SESSIONS[session]
        return frame(_long_rows(days, ok, entry, exit, stop))


# --------------------------------------------------------------------------------------------------------------
class LateDayMomentum:
    """Market intraday momentum from hedging demand (Baltussen, Da, Lammers & Martens 2021, 'Hedging demand and
    market intraday momentum', JFE). Hypothesis: option dealers (short gamma) and leveraged ETFs rebalance in the
    direction of the day's move near the close, so the return from the prior close (or today's open) to late
    afternoon predicts the return into the close. Differs from intraday_momentum (Gao et al.: first half hour).
    Rules: r = last price at `entry` vs `ref` (prior 16:00 cash close | today's 09:30 open). If |r| >= thr x sigma go
    with sign(r) at `entry` (market); exit at `exit`. Hard stop 0.5 x sigma_pts."""
    name = "late_day_momentum"
    GRID = {"ref": ["prev_close", "open"], "entry": ["15:30", "15:45"], "thr": [0.0, 0.25, 0.5],
            "exit": ["15:59", "16:10"]}

    @staticmethod
    def signals(days: Days, ref="prev_close", entry="15:30", thr=0.25, exit="15:59"):
        r0 = days.prev_cash_close() if ref == "prev_close" else days.open_at("09:30")
        pe = days.close_before(entry)
        sig, sp = days.sigma.to_numpy(), _sig_pts(days)
        r = pe / r0 - 1
        ok = np.isfinite(r) & np.isfinite(sp) & (np.abs(r) >= thr * sig) & (r != 0)
        t_in, t_out = days.ts(entry), days.ts(exit)
        rows = []
        for k in np.flatnonzero(ok):
            d = int(np.sign(r[k]))
            rows.append({"time": t_in[k], "direction": d, "entry": "market",
                         "stop": float(rnd(pe[k] - d * 0.5 * sp[k], up=(d == -1))), "target": FAR * d,
                         "exit_time": t_out[k]})
        return frame(rows)


# --------------------------------------------------------------------------------------------------------------
class NoiseArea:
    """Intraday momentum beyond the 'noise area' (Zarattini, Aziz & Barbon 2024, 'Beat the Market: An Effective
    Intraday Momentum Strategy for S&P500 ETF (SPY)'). Hypothesis: ordinary intraday wandering has a typical size for
    each time of day; a move beyond it signals an order-flow imbalance that tends to persist into the close.
    Rules: s(t) = mean over the prior `lookback` FULL cash sessions (a 16:00 bar exists; holiday half-days are
    skipped) of |price(t) / open(09:30) - 1| at the same time of day.
    Upper band = max(open, prior close) x (1 + mult x s(t)); lower = min(open, prior close) x (1 - mult x s(t)).
    At each checkpoint (every `check` min from 10:00 to 15:30), if price is above the upper band go long, below the
    lower band go short (market). Stop: open = back through the day's reference (max/min of open and prior close) |
    half = halfway back to it. Exit 15:55. SIMPLIFIED vs the paper: a fixed stop instead of the paper's checkpoint
    exit at max(band, VWAP), and no volatility sizing."""
    name = "noise_area"
    GRID = {"lookback": [10, 14, 20], "mult": [1.0, 1.5], "check": [30, 60], "stop": ["open", "half"],
            "vol": ["none", "skip_high"]}

    @staticmethod
    def signals(days: Days, lookback=14, mult=1.0, check=30, stop="open", vol="none"):
        o = days.open_at("09:30")
        pc = days.prev_cash_close()
        up_ref, dn_ref = np.fmax(o, pc), np.fmin(o, pc)
        ok_day = _vol_ok(days, vol) & np.isfinite(o) & np.isfinite(pc)
        full = np.isfinite(days.close_before("16:00"))       # used only for PRIOR days' noise estimate
        t_exit = days.ts("15:55")
        rows = []
        for m in range(30, 361, check):                        # 10:00 ... 15:30
            ck = clock_add("09:30", m)
            p = days.close_before(ck)
            move = np.abs(p / o - 1)
            good = np.flatnonzero(full & np.isfinite(move))
            avg = pd.Series(move[good]).rolling(lookback, min_periods=lookback).mean().to_numpy()
            j = np.searchsorted(good, np.arange(len(p)), side="left") - 1      # last full session strictly before
            s = np.where(j >= 0, avg[np.clip(j, 0, None)] if len(avg) else np.nan, np.nan)
            ub, lb = up_ref * (1 + mult * s), dn_ref * (1 - mult * s)
            t_ck = days.ts(ck)
            for d, hit, ref in ((1, p > ub, up_ref), (-1, p < lb, dn_ref)):
                for k in np.flatnonzero(ok_day & np.isfinite(s) & hit):
                    st = ref[k] - d * TICK if stop == "open" else (p[k] + ref[k]) / 2
                    st = float(rnd(st, up=(d == -1)))
                    if (p[k] - st) * d < 4 * TICK:
                        continue
                    rows.append({"time": t_ck[k], "direction": d, "entry": "market", "stop": st,
                                 "target": FAR * d, "exit_time": t_exit[k]})
        return frame(rows)


# --------------------------------------------------------------------------------------------------------------
@lru_cache(maxsize=8)
def _cum_pv(days: Days) -> tuple[np.ndarray, np.ndarray]:
    tp = (days.h + days.l + days.c) / 3
    return np.r_[0.0, np.cumsum(tp * days.v)], np.r_[0.0, np.cumsum(days.v)]


class VwapReversion:
    """Midday mean reversion to the session VWAP.
    Hypothesis: away from the open and the close, large deviations from the volume-weighted average price are mostly
    liquidity-driven (inventory, stop runs) and partly revert as liquidity providers step in. Counter-view: NQ
    trends intraday - this family tests whether midday reversion exists at all.
    Rules: VWAP from 09:30 over bars CLOSED by each 5-minute checkpoint in `window`; dev = (price - VWAP) /
    sigma_pts. If |dev| >= z, fade toward VWAP (market). Target: vwap = the VWAP level at entry | half = halfway to
    it. Stop: stop_mult x |price - VWAP| beyond the entry. Exit 15:55."""
    name = "vwap_reversion"
    GRID = {"z": [0.25, 0.4, 0.6], "stop_mult": [0.5, 1.0], "target": ["vwap", "half"],
            "window": ["10:30-15:00", "11:00-14:30"], "vol": ["none", "skip_high"]}

    @staticmethod
    def signals(days: Days, z=0.4, stop_mult=1.0, target="vwap", window="10:30-15:00", vol="none"):
        cpv, cv = _cum_pv(days)
        a = days.pos("09:30")
        sp = _sig_pts(days)
        ok_day = _vol_ok(days, vol) & (a >= 0) & np.isfinite(sp)
        w0, w1 = window.split("-")
        h0, m0 = map(int, w0.split(":"))
        h1, m1 = map(int, w1.split(":"))
        t_exit = days.ts("15:55")
        rows = []
        for mins in range(h0 * 60 + m0, h1 * 60 + m1 + 1, 5):
            ck = f"{mins // 60:02d}:{mins % 60:02d}"
            q = days.pos(ck)                                   # bars [a, q) have closed by the checkpoint
            p = days.close_before(ck)
            good = ok_day & (q > a) & np.isfinite(p)
            qa, aa = np.where(good, q, 0), np.where(good, a, 0)
            vol_sum = cv[qa] - cv[aa]
            vwap = np.where(good & (vol_sum > 0), (cpv[qa] - cpv[aa]) / np.where(vol_sum > 0, vol_sum, 1), np.nan)
            dev = (p - vwap) / sp
            t_ck = days.ts(ck)
            for k in np.flatnonzero(good & np.isfinite(dev) & (np.abs(dev) >= z)):
                d = -int(np.sign(dev[k]))                      # fade
                gap = abs(p[k] - vwap[k])
                tgt = vwap[k] if target == "vwap" else p[k] + d * gap / 2
                tgt = float(rnd(tgt, up=(d == -1)))
                st = float(rnd(p[k] - d * stop_mult * gap, up=(d == -1)))
                if (tgt - p[k]) * d < 2 * TICK or (p[k] - st) * d < 4 * TICK:
                    continue
                rows.append({"time": t_ck[k], "direction": d, "entry": "market", "stop": st, "target": tgt,
                             "exit_time": t_exit[k]})
        return frame(rows)

"""Focused factory, family 1: New York session strategies on NQ/MNQ. Each family states its hypothesis and
its combination of independent conditions BEFORE testing; parameter grids only vary the dials of that logic.

All share: a volatility regime filter (skip the day if today's expected volatility is in the top 20% of the
last year), hybrid exits (hard stop + time exit, optional trailing stop), and prop-legal flat-by-close.
Volatility unit sigma_pts = prior 20-day realized daily volatility x prior settle, in index points.
"""
from __future__ import annotations

import itertools

import numpy as np
import pandas as pd

from .common import Days, clock_add, frame, minutes_between, rnd, TICK

FAR = 1e9


def _grid(g: dict) -> list[dict]:
    return [dict(zip(g, v)) for v in itertools.product(*g.values())]


def _vol_ok(days: Days, vol: str) -> np.ndarray:
    if vol == "none":
        return np.ones(len(days.days), bool)
    return ~(days.sig_pct.to_numpy() > 0.8)  # skip_high; unknown percentile -> allowed


# --------------------------------------------------------------------------------------------------------------
class ORB:
    """Opening-range breakout.
    Hypothesis: the NY cash open concentrates institutional order flow; a break of the opening range means one
    side won the auction, and that imbalance tends to continue for the next 1-2 hours (momentum after price
    discovery). Conditions: (time-of-day window) + (range break trigger) + (volatility regime filter).
    Rules: OR = high/low of 09:30 to 09:30+N min. Stop orders 1 tick beyond each side, live until `until`.
    Stop: other side of OR | OR midpoint | 0.25 sigma. Target: 1R | 2R | none. Exit: N min after entry or 15:55.
    Optional trailing stop at 1R distance."""
    name = "orb"
    GRID = {"or_min": [5, 15, 30, 60], "until": ["11:00", "12:00"], "stop": ["or", "half", "sig"],
            "target": ["r1", "r2", "none"], "exit": ["60", "120", "15:55"], "trail": ["none", "r1"],
            "vol": ["none", "skip_high"]}

    @staticmethod
    def signals(days: Days, or_min=15, until="11:00", stop="or", target="r2", exit="120", trail="none", vol="none"):
        end = clock_add("09:30", or_min)
        hi, lo = days.range_between("09:30", end)
        t_end = days.ts(end)
        t_exit = days.ts("15:55")
        valid = minutes_between(end, until)
        sig_pts = (days.sigma * days.prev_settle).to_numpy()
        ok = _vol_ok(days, vol) & np.isfinite(hi) & (hi - lo >= 8 * TICK) & np.isfinite(sig_pts)
        rows = []
        for k in np.flatnonzero(ok):
            for d in (1, -1):
                entry = float(rnd(hi[k] + TICK, up=True)) if d == 1 else float(rnd(lo[k] - TICK, up=False))
                if stop == "or":
                    st = lo[k] - TICK if d == 1 else hi[k] + TICK
                elif stop == "half":
                    st = (hi[k] + lo[k]) / 2
                else:
                    st = entry - d * 0.25 * sig_pts[k]
                st = float(rnd(st, up=(d == -1)))
                risk = (entry - st) * d
                if risk < 4 * TICK:
                    continue
                tgt = FAR * d if target == "none" else float(rnd(entry + d * float(target[1:]) * risk, up=(d == -1)))
                row = {"time": t_end[k], "direction": d, "entry": "stop", "entry_level": entry, "stop": st,
                       "target": tgt, "valid_bars": valid, "trail": risk if trail == "r1" else 0.0}
                if exit == "15:55":
                    row["exit_time"] = t_exit[k]
                else:
                    row["max_hold"] = int(exit)
                rows.append(row)
        return frame(rows)


# --------------------------------------------------------------------------------------------------------------
class IntradayMomentum:
    """First-half-hour -> last-half-hour momentum (Gao, Han, Li & Zhou 2018, 'Market intraday momentum').
    Hypothesis: the morning return carries information (overnight news absorbed at the open); late-day
    rebalancing/hedging and informed traders push in the same direction into the close.
    Conditions: (morning return beyond a volatility-scaled threshold) + (optional late-session confirmation: the
    half hour before entry moved the same way) + (volatility regime filter).
    Rules: r = price(10:00) vs reference (prior cash close | 09:30 open). At `entry` go with sign(r) if
    |r| >= thr x sigma. Hard stop stop_sig x sigma_pts. Exit 16:00."""
    name = "intraday_momentum"
    GRID = {"ref": ["prev_close", "open"], "entry": ["15:00", "15:30"], "thr": [0.0, 0.25, 0.5],
            "stop_sig": [0.25, 0.5], "confirm": ["none", "late"], "vol": ["none", "skip_high"]}

    @staticmethod
    def signals(days: Days, ref="prev_close", entry="15:30", thr=0.25, stop_sig=0.25, confirm="none", vol="none"):
        p10 = days.close_before("10:00")
        r0 = days.prev_cash_close() if ref == "prev_close" else days.close_before("09:31")  # first RTH minute
        pe = days.close_before(entry)                    # last price known at the decision
        pc = days.close_before(clock_add(entry, -30))
        sig = days.sigma.to_numpy()
        sig_pts = sig * days.prev_settle.to_numpy()
        r = p10 / r0 - 1
        ok = _vol_ok(days, vol) & np.isfinite(r) & np.isfinite(pe) & np.isfinite(sig_pts) & (np.abs(r) >= thr * sig)
        ok &= r != 0
        if confirm == "late":
            ok &= np.sign(pe - pc) == np.sign(r)
        t_in, t_out = days.ts(entry), days.ts("16:00")
        rows = []
        for k in np.flatnonzero(ok):
            d = int(np.sign(r[k]))
            st = float(rnd(pe[k] - d * stop_sig * sig_pts[k], up=(d == -1)))
            rows.append({"time": t_in[k], "direction": d, "entry": "market", "stop": st, "target": FAR * d,
                         "exit_time": t_out[k]})
        return frame(rows)


# --------------------------------------------------------------------------------------------------------------
class OpenFade:
    """Overnight-gap fade at the NY open.
    Hypothesis: large overnight moves happen on thin liquidity; when the cash session opens and full liquidity
    arrives, part of an outsized gap tends to retrace. Conditions: (gap size beyond a volatility-scaled
    threshold) + (time-of-day: entry after the first minutes of the open) + (volatility regime filter).
    Rules: gap = open(09:30) - prior cash close, in sigma_pts. If |gap| >= g, fade it at 09:30+delay (market).
    Target: `fill` fraction of the gap back toward prior close. Stop: stop_sig x sigma_pts. Exit at `exit`."""
    name = "open_fade"
    GRID = {"g": [0.5, 1.0, 1.5], "delay": [0, 15, 30], "fill": [0.5, 1.0], "stop_sig": [0.3, 0.6],
            "exit": ["11:00", "13:00"], "vol": ["none", "skip_high"]}

    @staticmethod
    def signals(days: Days, g=1.0, delay=15, fill=0.5, stop_sig=0.3, exit="11:00", vol="none"):
        prev = days.prev_cash_close()
        sig_pts = (days.sigma * days.prev_settle).to_numpy()
        at = clock_add("09:30", delay)
        pe = days.close_before(at)                       # last price known at the decision
        gap = (pe - prev) / sig_pts
        ok = _vol_ok(days, vol) & np.isfinite(gap) & np.isfinite(pe) & (np.abs(gap) >= g)
        t_in, t_out = days.ts(at), days.ts(exit)
        rows = []
        for k in np.flatnonzero(ok):
            d = -int(np.sign(gap[k]))                       # fade
            tgt = float(rnd(pe[k] + d * fill * abs(pe[k] - prev[k]), up=(d == -1)))
            st = float(rnd(pe[k] - d * stop_sig * sig_pts[k], up=(d == -1)))
            if (tgt - pe[k]) * d <= 0:
                continue
            rows.append({"time": t_in[k], "direction": d, "entry": "market", "stop": st, "target": tgt,
                         "exit_time": t_out[k]})
        return frame(rows)


FAMILIES = {f.name: f for f in (ORB, IntradayMomentum, OpenFade)}


def variants(family) -> list[dict]:
    return _grid(family.GRID)

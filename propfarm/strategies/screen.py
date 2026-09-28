"""screen500 - a fixed recipe that generates intraday rules for a two-round screen (owner's idea, 2026-09-28).

Every rule is complete and fixed (no tuning): an ENTRY idea, FOLLOW or FADE, an optional FILTER, a STOP, a TARGET and
an EXIT. The full grammar is enumerated in a fixed order and 500 rules are drawn with a fixed seed, so the set is
decided before any result exists. Decisions use only closed 1m bars and completed sessions (Days helpers).

Entries (all times US/Eastern; sp = prior 20-day realized daily volatility x prior settle, in index points):
  orb   R-minute opening range from 09:30: follow = stop orders 1 tick beyond the range (OCO), fade = limit orders
        at the range edges back toward the middle; live until `until`.
  mom   at T, move since the 09:30 open >= k x sp: follow = with the move, fade = against it (market).
  gap   09:30 open vs the prior 16:00 close >= g x sp, decided at 09:31: follow / fade (market).
  vwap  at T, last price vs the session VWAP since 09:30 >= z x sp: follow = away from VWAP, fade = back to it.
  pdhl  prior session's 09:30-16:00 high/low: follow = stop orders beyond them (OCO), fade = limit orders at them;
        live from 09:30 until `until`.
  tod   fixed-time entry at T, fixed direction (long / short).
Filters: none | hi_vol / lo_vol (prior-day volatility percentile >= / < 50%) | trend_with / trend_against (prior
settle vs its 50-session average) | no_mon_fri.
Stop: 0.25 / 0.5 / 1.0 x sp from the entry level. Target: none / 1R / 2R. Exit: 30 / 60 / 120 minutes after entry,
or 15:55; everything also leaves by 15:55 and the engine's Lucid flat (16:44 / early closes).
Tick note: levels are rounded to 0.25 (NQ/ES tick); RTY's 0.10 tick means its levels sit on a 0.25 grid.
"""
from __future__ import annotations

import itertools

import numpy as np
import pandas as pd

from .common import TICK, Days, asof_before, clock_add, frame, rnd

FAR = 1e9
SEED = 20260928
N_RULES = 500

ENTRIES = (
    [{"kind": "orb", "R": r, "until": u, "mode": m} for r in (5, 15, 30, 60) for u in ("11:00", "13:00", "15:00")
     for m in ("follow", "fade")]
    + [{"kind": "mom", "T": t, "k": k, "mode": m} for t in ("10:00", "10:30", "11:00", "12:00", "13:30", "14:30", "15:00")
       for k in (0.1, 0.25, 0.5) for m in ("follow", "fade")]
    + [{"kind": "gap", "g": g, "mode": m} for g in (0.1, 0.25, 0.5) for m in ("follow", "fade")]
    + [{"kind": "vwap", "T": t, "z": z, "mode": m} for t in ("10:00", "10:30", "11:00", "12:00", "13:30", "14:30", "15:00")
       for z in (0.1, 0.25, 0.4) for m in ("follow", "fade")]
    + [{"kind": "pdhl", "until": u, "mode": m} for u in ("12:00", "15:00", "15:45") for m in ("follow", "fade")]
    + [{"kind": "tod", "T": t, "dir": d} for t in ("09:31", "10:00", "12:00", "14:00", "15:00", "15:30")
       for d in ("long", "short")]
)
FILTERS = ("none", "hi_vol", "lo_vol", "trend_with", "trend_against", "no_mon_fri")
STOPS = (0.25, 0.5, 1.0)
TARGETS = ("none", "1R", "2R")
EXITS = ("30", "60", "120", "close")


def grammar() -> list[dict]:
    return [{**e, "filter": f, "stop": s, "target": t, "exit": x}
            for e, f, s, t, x in itertools.product(ENTRIES, FILTERS, STOPS, TARGETS, EXITS)]


def generate(n: int = N_RULES, seed: int = SEED) -> list[dict]:
    """The n rules of the screen: a fixed-seed sample (without replacement) of the enumerated grammar."""
    g = grammar()
    pick = np.sort(np.random.default_rng(seed).choice(len(g), n, replace=False))
    return [{"id": int(i), **g[int(j)]} for i, j in enumerate(pick)]


def _trend(days: Days, d1: pd.DataFrame, n: int = 50) -> np.ndarray:
    c = d1["close"].copy()
    c.index = c.index.tz_localize(None) if c.index.tz is not None else c.index
    return np.sign(asof_before(c / c.rolling(n, min_periods=n).mean() - 1, days.days).to_numpy())


def _allowed(rule: dict, d: int, i: int, trend, pct, dow) -> bool:
    f = rule["filter"]
    if f == "none":
        return True
    if f == "hi_vol":
        return bool(pct[i] >= 0.5)
    if f == "lo_vol":
        return bool(pct[i] < 0.5)
    if f == "trend_with":
        return bool(trend[i] == d)
    if f == "trend_against":
        return bool(trend[i] == -d)
    return dow[i] not in (0, 4)                                  # no_mon_fri


def _vwap(days: Days, clock: str) -> np.ndarray:
    """Session VWAP (closes x volume) of the bars from 09:30 up to, not including, `clock`, per day."""
    cv, cvol = np.r_[0.0, np.cumsum(days.c * days.v)], np.r_[0.0, np.cumsum(days.v)]
    a, b = days.pos("09:30"), days.pos(clock)
    out = np.full(len(a), np.nan)
    ok = (a >= 0) & (b > a)
    vol = cvol[b[ok]] - cvol[a[ok]]
    out[ok] = np.where(vol > 0, (cv[b[ok]] - cv[a[ok]]) / np.where(vol > 0, vol, 1), np.nan)
    return out


def signals(days: Days, d1: pd.DataFrame, rule: dict) -> pd.DataFrame:
    sp = (days.sigma * days.prev_settle).to_numpy()
    trend, pct = _trend(days, d1), days.sig_pct.to_numpy()
    dow = pd.DatetimeIndex(days.days).dayofweek
    k_stop, tgt_r = rule["stop"], {"none": 0.0, "1R": 1.0, "2R": 2.0}[rule["target"]]
    t_close = days.ts("15:55")
    hold = None if rule["exit"] == "close" else int(rule["exit"])
    rows = []

    def add(i, t_dec, d, kind, level, until_clock, grp=None):
        if not _allowed(rule, d, i, trend, pct, dow):
            return
        risk = k_stop * sp[i]
        if not np.isfinite(risk) or risk < 4 * TICK or pd.isna(t_dec) or not np.isfinite(level):
            return
        lvl = float(rnd(level, up=(d == 1) if kind == "stop" else (d == -1)))
        st = float(rnd(lvl - d * risk, up=(d == -1)))
        tg = float(rnd(lvl + d * tgt_r * risk, up=(d == 1))) if tgt_r > 0 else FAR * d   # never easier to reach
        row = {"time": t_dec, "direction": d, "entry": kind, "entry_level": lvl, "stop": st, "target": tg,
               "exit_time": t_close[i], "max_hold": hold if hold is not None else np.nan}
        if kind != "market":
            row["valid_bars"] = _span(t_dec, until_clock, days, i)
        if grp is not None:
            row["oco"] = grp
        rows.append(row)

    k = rule["kind"]
    if k == "orb":
        end = clock_add("09:30", rule["R"])
        hi, lo = days.range_between("09:30", end)
        t_dec = days.ts(end)
        for i in range(len(sp)):
            if not (np.isfinite(hi[i]) and np.isfinite(lo[i])) or hi[i] <= lo[i]:
                continue
            if rule["mode"] == "follow":
                add(i, t_dec[i], 1, "stop", hi[i] + TICK, rule["until"], grp=i)
                add(i, t_dec[i], -1, "stop", lo[i] - TICK, rule["until"], grp=i)
            else:
                add(i, t_dec[i], -1, "limit", hi[i], rule["until"], grp=i)
                add(i, t_dec[i], 1, "limit", lo[i], rule["until"], grp=i)
    elif k in ("mom", "vwap", "gap"):
        if k == "gap":
            clock = "09:31"
            ref = days.close_before(clock)
            move = days.open_at("09:30") - days.prev_cash_close()
            thr = rule["g"]
        else:
            clock = rule["T"]
            ref = days.close_before(clock)
            move = ref - (days.open_at("09:30") if k == "mom" else _vwap(days, clock))
            thr = rule["k"] if k == "mom" else rule["z"]
        t_dec = days.ts(clock)
        for i in range(len(sp)):
            if not (np.isfinite(move[i]) and np.isfinite(ref[i]) and np.isfinite(sp[i])) or move[i] == 0:
                continue
            if abs(move[i]) < thr * sp[i]:
                continue
            d = int(np.sign(move[i])) * (1 if rule["mode"] == "follow" else -1)
            add(i, t_dec[i], d, "market", ref[i], None)
    elif k == "pdhl":
        hi, lo = days.range_between("09:30", "16:00")
        hi, lo = np.r_[np.nan, hi[:-1]], np.r_[np.nan, lo[:-1]]    # the PRIOR session's range
        t_dec = days.ts("09:30")
        for i in range(len(sp)):
            if not (np.isfinite(hi[i]) and np.isfinite(lo[i])):
                continue
            if rule["mode"] == "follow":
                add(i, t_dec[i], 1, "stop", hi[i] + TICK, rule["until"], grp=i)
                add(i, t_dec[i], -1, "stop", lo[i] - TICK, rule["until"], grp=i)
            else:
                add(i, t_dec[i], -1, "limit", hi[i], rule["until"], grp=i)
                add(i, t_dec[i], 1, "limit", lo[i], rule["until"], grp=i)
    else:                                                          # tod
        clock, d = rule["T"], (1 if rule["dir"] == "long" else -1)
        ref = days.close_before(clock)
        t_dec = days.ts(clock)
        for i in range(len(sp)):
            if np.isfinite(ref[i]):
                add(i, t_dec[i], d, "market", ref[i], None)
    return frame(rows)


def _span(t_dec, until_clock: str, days: Days, i: int) -> int:
    """Minutes an order stays live: from its decision time to `until` on the same session."""
    end = days.ts(until_clock)[i]
    if pd.isna(end) or pd.isna(t_dec):
        return 1
    return int(max((end - t_dec) / pd.Timedelta(minutes=1), 1))


"""Batch 10 (2026-09-28): DEALER GAMMA - new information, not a new price pattern.

Who pays us: S&P 500 option market makers delta-hedge. When their net gamma is NEGATIVE they must buy after the
market rises and sell after it falls, and much of that hedging is done into the close, so the day's move tends to
continue in the last half hour. Baltussen, Da, Lammers & Martens (2021, JFE, 'Hedging demand and market intraday
momentum'): the return from the previous close to 30 minutes before the close predicts the last half hour
(S&P futures 1974-2020; Sharpe 1.73 before costs), and the effect lives on negative-gamma days (coefficient 6.63,
t 4.78) not positive-gamma days (0.82, t 1.03). Our unconditional version (late_day_momentum@v1, MNQ 2019-2025) FAILED;
the gamma filter is the new information. Gamma source: SqueezeMetrics GEX (free daily history from 2011; value dated D
is published ~05:30 ET on D+1 - decisions here are at 15:30/15:45 of a later session, so always after publication).
Caveat: a vendor estimate (their dealer-positioning model), computed with a method designed after much of the
history - not the paper's exact measure.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .common import Days, asof_before, frame
from .rebalance import nyse_open

FAR = 1e9


def _series(df: pd.DataFrame) -> pd.Series:
    s = df["close"].dropna().sort_index()
    idx = s.index.tz_localize(None) if s.index.tz is not None else s.index
    return pd.Series(s.to_numpy(dtype=float), index=pd.DatetimeIndex(idx).normalize())


def _low_rank(s: pd.Series, n: int = 252, minp: int = 126) -> pd.Series:
    """Rank (0..1) of each value among the previous n finite values; NaN until minp exist."""
    def f(w):
        last, prev = w[-1], w[:-1]
        prev = prev[np.isfinite(prev)]
        return (prev < last).mean() if np.isfinite(last) and len(prev) >= minp else np.nan
    return s.rolling(n + 1, min_periods=1).apply(f, raw=True)


def _session_close(days: Days) -> np.ndarray:
    """Each session's cash close: the 16:00 price, or on an early-close day (13:00) the last bar before the halt."""
    c16 = days.close_before("16:00")
    p = days.idx.searchsorted(days.ts("16:00"), side="left") - 1          # last bar before 16:00 ET
    ok = p >= 0
    last = np.full(len(c16), np.nan)
    t_last = days.idx[np.clip(p, 0, None)]
    same = ok & (np.asarray(t_last >= days.ts("12:00")))                    # still that session's cash day
    last[same] = days.c[p[same]]
    return np.where(np.isfinite(c16), c16, last)


class GammaMomentum:
    """Negative-gamma intraday momentum (Baltussen, Da, Lammers & Martens 2021). Hypothesis: on sessions that follow
    a day when S&P option dealers were short gamma, the move from the previous 16:00 cash close to `entry` continues
    into the 16:00 close, because dealers' hedging trades in the same direction. Rules (NYSE sessions only):
    gamma = neg -> the latest published GEX (dated before the session) is below 0 | low20 -> it is in the lowest 20%
    of its previous year (no trade if the latest GEX is > 7 days old). r = last price before `entry` / previous NYSE
    session's cash close (16:00, or its last bar on an early-close day) - 1; |r| >= thr x sigma
    (thr 0 = any move). Trade sign(r) with a market order at `entry` (15:30 = the paper's last half hour | 15:45),
    exit at 16:00. No stop (the Lucid daily loss limit applies in every simulated eval). Skipped: early-close days
    (no bar at `entry`). Ablation: gamma = any -> the same rule on every session with GEX available (the unconditional
    momentum that failed before; the filter must beat it)."""
    name = "gamma_momentum"
    GRID = {"gamma": ["neg", "low20"], "thr": [0.0, 0.25], "entry": ["15:30", "15:45"]}

    @staticmethod
    def signals(days: Days, gex: pd.DataFrame, gamma="neg", thr=0.0, entry="15:30"):
        D = pd.DatetimeIndex(days.days)
        g = _series(gex)
        gv = asof_before(g, D).to_numpy()
        src = asof_before(pd.Series(g.index.values.astype("datetime64[ns]").astype("int64"), index=g.index,
                                    dtype=float), D).to_numpy()
        fresh = np.isfinite(gv) & ((D.values.astype("datetime64[ns]").astype("int64") - src) / 86_400e9 <= 7)
        if gamma == "neg":
            cond = fresh & (gv < 0)
        elif gamma == "low20":
            cond = fresh & (asof_before(_low_rank(g), D).to_numpy() <= 0.2)
        else:
            cond = fresh                                   # ablation: same sessions with GEX available, no filter
        cash = nyse_open(D)
        prev = pd.Series(np.where(cash, _session_close(days), np.nan)).shift(1).ffill(limit=3).to_numpy()
        r = days.close_before(entry) / prev - 1
        sig = days.sigma.to_numpy()
        ok = (cash & cond & np.isfinite(r) & np.isfinite(sig) & (r != 0) & (np.abs(r) >= thr * sig)
              & (days.pos(entry) >= 0))
        t_in, t_out = days.ts(entry), days.ts("16:00")
        rows = []
        for k in np.flatnonzero(ok):
            if pd.isna(t_in[k]) or pd.isna(t_out[k]):
                continue
            d = int(np.sign(r[k]))
            rows.append({"time": t_in[k], "direction": d, "entry": "market", "stop": -FAR * d, "target": FAR * d,
                         "exit_time": t_out[k]})
        return frame(rows)

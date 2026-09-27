"""Exploration studies: does a per-minute feature predict forward returns? (information coefficient, not a backtest)

Everything is laid on a day x minute-of-RTH grid (09:30 = column 0 ... 15:59 = column 389) so timing is explicit:
a feature in column m is known at the END of bar m; a trade enters at the OPEN of bar m+1+delay.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import rankdata

ET = "America/New_York"
N_RTH = 390  # 09:30 .. 15:59


def grid(s: pd.Series, before: str | None = None) -> pd.DataFrame:
    """Series (UTC minute index) -> DataFrame [ET date x minute-of-RTH]. Missing minutes are NaN.
    `before` (YYYY-MM-DD): drop every ET date on/after it (keeps the vault out)."""
    et = s.index.tz_convert(ET)
    m = (et.hour * 60 + et.minute) - (9 * 60 + 30)
    keep = (m >= 0) & (m < N_RTH)
    d = pd.DataFrame({"day": et.date[keep], "m": m[keep], "v": s.to_numpy()[keep]})
    if before is not None:
        d = d[d["day"] < pd.Timestamp(before).date()]
    g = d.pivot_table(index="day", columns="m", values="v", aggfunc="last")
    return g.reindex(columns=range(N_RTH))


def forward(open_g: pd.DataFrame, h: int, delay: int = 0) -> pd.DataFrame:
    """R[d, m] = open[m+1+delay+h] - open[m+1+delay]; NaN where either bar is missing or past 15:59."""
    o = open_g.to_numpy(float)
    out = np.full_like(o, np.nan)
    a, b = 1 + delay, 1 + delay + h
    if b < N_RTH:
        out[:, : N_RTH - b] = o[:, b:] - o[:, a: N_RTH - b + a]
    return pd.DataFrame(out, index=open_g.index, columns=open_g.columns)


def rolling_sum(g: pd.DataFrame, n: int) -> pd.DataFrame:
    """Sum over columns m-n+1..m within the day (NaN until n bars are available)."""
    return g.T.rolling(n, min_periods=n).sum().T


def daily_ic(feat: pd.DataFrame, ret: pd.DataFrame, first_m: int = 5, min_bars: int = 100) -> pd.Series:
    """Spearman correlation between feature and forward return, per day, over eligible bars.

    WARNING (orderflow pilot, 2026-09-27): only valid for increment-type features (this bar's flow, a return).
    A LEVEL feature (anything cumulative since the open) shows a large negative IC even on a pure random walk,
    because within one day the path's high points are followed by declines relative to that day's own mean.
    Use first differences, or report it next to a random-walk placebo."""
    f, r = feat.to_numpy(float), ret.reindex(index=feat.index).to_numpy(float)
    out = {}
    for i, day in enumerate(feat.index):
        x, y = f[i, first_m:], r[i, first_m:]
        ok = np.isfinite(x) & np.isfinite(y)
        if ok.sum() < min_bars:
            continue
        rx, ry = rankdata(x[ok]), rankdata(y[ok])
        sx, sy = rx.std(), ry.std()
        if sx == 0 or sy == 0:
            continue
        out[day] = float(((rx - rx.mean()) * (ry - ry.mean())).mean() / (sx * sy))
    return pd.Series(out, dtype=float)


def t_stat(x: pd.Series) -> float:
    x = x.dropna()
    return float(x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))) if len(x) > 2 and x.std(ddof=1) > 0 else float("nan")


def decile_trades(feat: pd.DataFrame, ret: pd.DataFrame, lo: float, hi: float, sign: float,
                  first_m: int = 5) -> pd.Series:
    """Signed forward move of every top/bottom-decile bar: +sign when feature >= hi, -sign when <= lo.
    Returns one value per trade indexed by day (overlapping trades allowed: this measures edge per trade)."""
    f = feat.to_numpy(float)[:, first_m:]
    r = ret.reindex(index=feat.index).to_numpy(float)[:, first_m:]
    pos = np.where(f >= hi, sign, np.where(f <= lo, -sign, 0.0))
    ok = (pos != 0) & np.isfinite(r)
    days = np.repeat(np.asarray(feat.index, dtype=object)[:, None], f.shape[1], axis=1)
    return pd.Series((pos * r)[ok], index=days[ok])

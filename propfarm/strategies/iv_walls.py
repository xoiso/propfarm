"""IV walls (volatility expected-move bands) - fade the band edges.

Source idea: a trader's "IV walls" = expected-move band around the prior settle, sized from volatility, set at
~90% confidence (z = 1.645). Rule: short a tag of the upper wall, buy a tag of the lower wall, stop just outside.

Hypothesis: daily ranges are bounded by volatility; when price reaches an extreme of its expected range it has
used up its "budget" and tends to revert. Counter-hypothesis: touching the band is itself evidence of a trend
or news day, where fades get run over.

Versions:
  vol_source="hv"  - historical (realized) volatility from past daily closes (free, uses our data)
  vol_source="vxn" - implied volatility from the VXN index (needs VXN daily history in the store)

No lookahead: volatility and anchor use only closed prior days; orders are placed at the day's start.
"""
from __future__ import annotations

import itertools

import numpy as np
import pandas as pd
from scipy.stats import norm

from ..data.sessions import ET, trading_day

TICK = 0.25
DEFAULT_GRID = {
    "z": [1.28, 1.645, 2.0],
    "lookback": [10, 20],
    "stop_sigma": [0.15, 0.30],
    "target": ["half", "r1", "r2"],
    "session": ["all", "rth"],
}


def grid(g: dict = DEFAULT_GRID) -> list[dict]:
    return [dict(zip(g, v)) for v in itertools.product(*g.values())]


def walls(daily: pd.DataFrame, z: float, lookback: int, vol: pd.Series | None = None,
          days: pd.Index | None = None) -> pd.DataFrame:
    """Per trading day: anchor (last completed settle), daily sigma (fraction), upper/lower wall.
    Uses ONLY daily rows strictly before each day (as-of), so it works before today's daily bar exists."""
    from .common import asof_before
    c = daily["close"].copy()
    if c.index.tz is not None:
        c.index = c.index.tz_localize(None)  # trading-day labels, naive (matches sessions.trading_day)
    if vol is None:  # realized vol of daily log returns up to each row
        sig_row = np.log(c).diff().rolling(lookback).std()
    else:            # annualized implied vol in %, e.g. VXN 22.5 -> daily sigma
        sig_row = vol.reindex(c.index).ffill() / 100 / np.sqrt(252)
    if days is None:
        days = c.index
    days = pd.Index(days)
    a = asof_before(c, days)
    sig = asof_before(sig_row, days)
    w = pd.DataFrame({"anchor": a, "sigma": sig})
    w["upper"] = a * np.exp(z * sig)
    w["lower"] = a * np.exp(-z * sig)
    return w.dropna()


def calibration(daily: pd.DataFrame, bars_1m: pd.DataFrame, zs=(1.0, 1.28, 1.645, 2.0), lookback: int = 20) -> pd.DataFrame:
    """How often each band is touched intraday vs. closed outside - the '90% stays inside' claim, measured."""
    td = trading_day(bars_1m.index)
    hi = bars_1m["high"].groupby(td).max()
    lo = bars_1m["low"].groupby(td).min()
    rows = []
    for z in zs:
        w = walls(daily, z, lookback)
        d = w.index.intersection(hi.index)
        w = w.loc[d]
        cl = daily["close"].set_axis(daily.index.tz_localize(None) if daily.index.tz is not None else daily.index).reindex(d)
        touch = (hi.loc[d] >= w["upper"]) | (lo.loc[d] <= w["lower"])
        outside = (cl >= w["upper"]) | (cl <= w["lower"])
        rows.append({"z": z, "nominal_inside": float(2 * norm.cdf(z) - 1),
                     "days": len(d), "touched_a_wall": float(touch.mean()), "closed_outside": float(outside.mean())})
    return pd.DataFrame(rows)


def _round(x: float, up: bool) -> float:
    return (np.ceil if up else np.floor)(x / TICK) * TICK


def signals(daily: pd.DataFrame, bars_1m_index: pd.DatetimeIndex, z: float = 1.645, lookback: int = 20,
            stop_sigma: float = 0.15, target: str = "half", session: str = "all", vol: pd.Series | None = None,
            first_bar: pd.Series | None = None) -> pd.DataFrame:
    if first_bar is None:
        first_bar = pd.Series(bars_1m_index, index=trading_day(bars_1m_index)).groupby(level=0).first()
    w = walls(daily, z, lookback, vol, days=first_bar.index)
    out = []
    for day, r in w.iterrows():
        if day not in first_bar.index:
            continue
        start = first_bar.loc[day]
        if session == "rth":  # orders go live at 09:30 ET on the trading day's calendar date
            start = max(start, (pd.Timestamp(day) + pd.Timedelta(hours=9, minutes=30)).tz_localize(ET).tz_convert("UTC"))
        s_abs = r["sigma"] * r["anchor"]  # sigma in points
        for d, wall in ((-1, r["upper"]), (1, r["lower"])):
            entry = _round(wall, up=(d == -1))            # short a bit higher / buy a bit lower: never better than the wall
            stop = _round(entry - d * stop_sigma * s_abs, up=(d == -1))
            risk = (entry - stop) * d
            if risk < 4 * TICK:
                continue
            if target == "half":
                tgt = entry + d * 0.5 * abs(entry - r["anchor"])
            elif target == "anchor":
                tgt = r["anchor"]
            else:
                tgt = entry + d * float(target[1:]) * risk
            tgt = _round(tgt, up=(d == -1))
            out.append({"time": start, "direction": d, "entry": "limit", "entry_level": entry, "stop": stop,
                        "target": tgt, "valid_bars": 24 * 60})
    if not out:
        return pd.DataFrame(columns=["direction", "entry", "entry_level", "stop", "target", "valid_bars"], index=pd.DatetimeIndex([], tz="UTC", name="time"))
    return pd.DataFrame(out).set_index("time").sort_index()

"""Synthetic 1m NQ-like data for factory tests: Globex hours, optional planted intraday-momentum edge."""
from __future__ import annotations

import numpy as np
import pandas as pd

from propfarm.data.resample import resample
from propfarm.data.sessions import ET
from propfarm.data.validate import _futures_open


def make(days: int = 520, start: str = "2021-01-04", edge: float = 0.0, seed: int = 0) -> tuple[pd.DataFrame, pd.DataFrame]:
    """edge > 0 plants: sign(09:30->10:00 return) continues during 15:30->16:00 with drift `edge` pts/min."""
    rng = np.random.default_rng(seed)
    end = pd.Timestamp(start) + pd.tseries.offsets.BDay(days)
    idx = pd.date_range(start, end, freq="1min", tz="UTC")
    idx = idx[_futures_open(idx)]
    et = idx.tz_convert(ET)
    mins = et.hour * 60 + et.minute
    rth = (mins >= 570) & (mins < 960)
    vol = np.where(rth, 3.0, 1.2)
    steps = rng.normal(0, vol)
    if edge:
        cal = et.normalize()
        s = pd.Series(steps, index=idx)
        morning = s[(mins >= 570) & (mins < 600)].groupby(cal[(mins >= 570) & (mins < 600)]).sum()
        sign = np.sign(morning.reindex(cal).to_numpy())
        late = (mins >= 930) & (mins < 960)
        steps = steps + np.where(late, np.nan_to_num(sign) * edge, 0.0)
    c = 15000 + np.cumsum(steps)
    o = np.r_[c[0], c[:-1]]
    wig = np.abs(rng.normal(0, vol * 0.6))
    df = pd.DataFrame({"open": o, "high": np.maximum(o, c) + wig, "low": np.minimum(o, c) - wig, "close": c,
                       "volume": 100.0}, index=idx)
    for k in ("open", "high", "low", "close"):
        df[k] = np.round(df[k] * 4) / 4
    df["high"] = df[["open", "high", "close"]].max(axis=1)
    df["low"] = df[["open", "low", "close"]].min(axis=1)
    return df, resample(df, "1d")


def make_ext(d1: pd.DataFrame, names, seed: int = 0) -> dict:
    """Random-walk external DAILY series (Yahoo-like: one row per weekday, UTC-midnight date index, row dated D =
    D's 16:00 ET close) covering the synthetic futures period - for the lookahead audit of families that read
    Context.ext."""
    rng = np.random.default_rng(seed + 991)
    d = d1.index.tz_localize(None) if d1.index.tz is not None else d1.index
    dates = pd.bdate_range(pd.DatetimeIndex(d).min() - pd.Timedelta(days=45), pd.DatetimeIndex(d).max())
    out = {}
    for k, n in enumerate(names):
        if n == "GEX":                                   # dealer gamma: crosses zero (own rng: others unchanged)
            g = np.random.default_rng(seed + 4242)
            x = np.zeros(len(dates))
            for i in range(1, len(dates)):
                x[i] = 0.9 * x[i - 1] + g.normal()
            c = x * 1e3
            out[n] = pd.DataFrame({"open": c, "high": c, "low": c, "close": c, "volume": 1.0},
                                  index=dates.tz_localize("UTC").rename("ts"))
            continue
        c = 100 * np.exp(np.cumsum(rng.normal(0, 0.01 if k % 2 == 0 else 0.004, len(dates))))
        o = np.r_[c[0], c[:-1]]
        out[n] = pd.DataFrame({"open": o, "high": np.maximum(o, c), "low": np.minimum(o, c), "close": c,
                               "volume": 1e6}, index=dates.tz_localize("UTC").rename("ts"))
    return out

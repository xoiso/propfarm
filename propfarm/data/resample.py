"""Resample 1m OHLCV to higher timeframes. Bars are labelled by their OPEN time (no lookahead)."""
from __future__ import annotations

import pandas as pd

from .sessions import trading_day

RULES = {"1m": "1min", "5m": "5min", "15m": "15min", "1h": "1h"}
AGG = {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}


def resample(df: pd.DataFrame, timeframe: str) -> pd.DataFrame:
    extra = {c: ("max" if c == "roll" else "last") for c in df.columns if c not in AGG}
    agg = {**AGG, **extra}
    if timeframe == "1m":
        return df
    if timeframe == "1d":
        out = df.groupby(trading_day(df.index)).agg(agg)
        out.index = pd.DatetimeIndex(out.index).tz_localize("UTC")
        out.index.name = "ts"
        if "roll" in out:
            out["roll"] = out["roll"].astype(bool)
        return out
    out = df.resample(RULES[timeframe], label="left", closed="left").agg(agg)
    out = out.dropna(subset=["open"])
    if "roll" in out:
        out["roll"] = out["roll"].astype(bool)
    return out

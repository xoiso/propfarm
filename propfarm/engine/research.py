"""Shared research helpers. The original single-split Research runner was retired in the 2026-09-25 audit
(it read vault data and used one favourable split); use propfarm.lab.pipeline instead."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from ..costs import FuturesCost
from ..data.sessions import trading_day
from ..farm import simulator as farm
from . import metrics
from .backtest import ExecConfig, simulate

RESULTS = Path(__file__).resolve().parents[2] / "results"



@dataclass
class Split:
    train: pd.Index
    val: pd.Index
    oos: pd.Index

    @classmethod
    def chrono(cls, days: pd.Index, f_train=0.70, f_val=0.15) -> "Split":
        n = len(days)
        a, b = int(n * f_train), int(n * (f_train + f_val))
        return cls(days[:a], days[a:b], days[b:])


def trades_in(trades: pd.DataFrame, days: pd.Index) -> pd.DataFrame:
    if trades.empty:
        return trades
    d = trading_day(pd.DatetimeIndex(trades["entry_time"]))
    return trades[np.isin(d, days)]


def random_baseline(sig: pd.DataFrame, bars_1m: pd.DataFrame, candidate_times: pd.DatetimeIndex, cost: FuturesCost,
                    cfg: ExecConfig, reps: int = 50, seed: int = 0) -> np.ndarray:
    """Same number of trades, same stop distances and reward:risk, but random entry times and directions,
    entered at market. Returns mean net $ per trade for each repetition."""
    rng = np.random.default_rng(seed)
    if sig.empty:
        return np.array([])
    risk = ((sig["entry_level"] - sig["stop"]) * sig["direction"]).to_numpy()
    rr = ((sig["target"] - sig["entry_level"]) * sig["direction"]).to_numpy() / risk
    close = bars_1m["close"]
    out = []
    for _ in range(reps):
        t = pd.DatetimeIndex(np.sort(rng.choice(candidate_times, len(sig), replace=False)))
        px = close.reindex(t, method="ffill").to_numpy()
        d = rng.choice([-1, 1], len(sig))
        s = pd.DataFrame({"direction": d, "entry": "market", "stop": px - d * risk, "target": px + d * risk * rr},
                         index=t)
        tr = simulate(bars_1m, s, cost, cfg)
        out.append(tr["net_pnl"].mean() if len(tr) else np.nan)
    return np.array(out)

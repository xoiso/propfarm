"""Performance metrics, plus the two selection-bias checks that matter when many variants are tried:

- Deflated Sharpe Ratio (Bailey & Lopez de Prado 2014): probability the true Sharpe > 0 after accounting for
  the number of variants tried, their Sharpe dispersion, sample length, skew and kurtosis.
- PBO via CSCV (Bailey, Borwein, Lopez de Prado, Zhu 2015): how often the in-sample winner ranks below the
  median out-of-sample across all half/half splits of time. ~0.5 = pure luck, low = selection generalises.
"""
from __future__ import annotations

from itertools import combinations
from math import comb

import numpy as np
import pandas as pd
from scipy import stats

from ..data.sessions import trading_day

EULER = 0.5772156649


def daily_pnl(trades: pd.DataFrame, days: pd.Index | None = None) -> pd.Series:
    """Net P&L per CME trading day (days without trades = 0 when `days` is given)."""
    if trades.empty:
        return pd.Series(0.0, index=days if days is not None else pd.Index([]))
    s = trades.groupby(trading_day(pd.DatetimeIndex(trades["exit_time"])))["net_pnl"].sum()
    return s.reindex(days, fill_value=0.0) if days is not None else s


def summary(trades: pd.DataFrame, days: pd.Index) -> dict:
    n = len(trades)
    if n == 0:
        return {"trades": 0}
    pnl = trades["net_pnl"]
    wins, losses = pnl[pnl > 0], pnl[pnl <= 0]
    dp = daily_pnl(trades, days)
    eq = dp.cumsum()
    dd = eq - eq.cummax()
    underwater = (dd < 0).astype(int)
    runs = underwater.groupby((underwater != underwater.shift()).cumsum()).cumsum()
    sd = dp.std(ddof=1)
    downside = dp[dp < 0].std(ddof=1) if (dp < 0).sum() > 1 else np.nan
    r = trades["R"]
    hold = (pd.to_datetime(trades["exit_time"]) - pd.to_datetime(trades["entry_time"])).dt.total_seconds()
    return {
        "trades": n,
        "win_rate": len(wins) / n,
        "avg_R": r.mean(),
        "expectancy_usd": pnl.mean(),
        "profit_factor": wins.sum() / -losses.sum() if losses.sum() < 0 else np.inf,
        "net_pnl": pnl.sum(),
        "costs": trades["costs"].sum(),
        "sharpe": dp.mean() / sd * np.sqrt(252) if sd > 0 else np.nan,
        "sortino": dp.mean() / downside * np.sqrt(252) if downside and downside > 0 else np.nan,
        "max_dd_usd": -dd.min(),
        "max_dd_days": int(runs.max()) if len(runs) else 0,
        "sqn": np.sqrt(n) * r.mean() / r.std(ddof=1) if n > 1 and r.std(ddof=1) > 0 else np.nan,
        "t_stat": np.sqrt(n) * pnl.mean() / pnl.std(ddof=1) if n > 1 and pnl.std(ddof=1) > 0 else np.nan,
        "exposure": hold.sum() / (len(days) * 23 * 3600),
        "trades_per_day": n / max(len(days), 1),
    }


def deflated_sharpe(daily: pd.Series, n_trials: int, trial_sharpes: np.ndarray | None = None) -> float:
    """Probability (0-1) the strategy's true (per-period) Sharpe exceeds the best Sharpe expected from
    `n_trials` UNSKILLED variants. Default (trial_sharpes=None) uses the null sampling variance 1/T, i.e. the
    benchmark is 'best of n_trials pure-luck strategies'. Passing the cross-section of trial Sharpes (the
    original paper's estimator) over-penalises when many variants share a real edge - see audit 2026-09-25."""
    x = daily.to_numpy(dtype=float)
    T = len(x)
    if T < 10 or x.std(ddof=1) == 0:
        return np.nan
    sr = x.mean() / x.std(ddof=1)
    var_sr = np.var(trial_sharpes, ddof=1) if trial_sharpes is not None and len(trial_sharpes) > 1 else 1.0 / T
    if n_trials <= 1:
        sr0 = 0.0
    else:
        sr0 = np.sqrt(var_sr) * ((1 - EULER) * stats.norm.ppf(1 - 1 / n_trials) + EULER * stats.norm.ppf(1 - 1 / (n_trials * np.e)))
    g3, g4 = stats.skew(x), stats.kurtosis(x, fisher=False)
    denom = np.sqrt(max(1 - g3 * sr + (g4 - 1) / 4 * sr ** 2, 1e-12))
    return float(stats.norm.cdf((sr - sr0) * np.sqrt(T - 1) / denom))


def pbo_cscv(perf: pd.DataFrame, n_blocks: int = 10) -> float:
    """perf: rows = time periods (e.g. days), columns = variants, values = P&L. Returns PBO in [0, 1]."""
    M = perf.to_numpy(dtype=float)
    T, N = M.shape
    if N < 2 or T < n_blocks * 2:
        return np.nan
    blocks = np.array_split(np.arange(T), n_blocks)
    logits = []
    for is_ids in combinations(range(n_blocks), n_blocks // 2):
        is_rows = np.concatenate([blocks[i] for i in is_ids])
        oos_rows = np.concatenate([blocks[i] for i in range(n_blocks) if i not in is_ids])
        def score(rows):
            sub = M[rows]
            sd = sub.std(axis=0, ddof=1)
            return np.where(sd > 0, sub.mean(axis=0) / np.where(sd > 0, sd, 1), -np.inf)
        best = int(np.argmax(score(is_rows)))
        oos = score(oos_rows)
        rank = (stats.rankdata(oos)[best]) / (N + 1)  # relative rank in (0,1)
        logits.append(np.log(rank / (1 - rank)))
    return float(np.mean(np.array(logits) <= 0))


def n_cscv_splits(n_blocks: int) -> int:
    return comb(n_blocks, n_blocks // 2)

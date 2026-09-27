"""Capacity: how much size can an edge take before trading costs eat it?
Owner principle (2026-09-27): never assume more capital = proportionally more profit.

Cost per side for an order of q NQ-equivalent contracts, in points, in a 30-minute RTH bucket:
    half_spread + max(book_walk(q), Y * sigma_1m * sqrt(max(q - l1, 0) / vol_1m))
  (an order that fits inside the best level pays the half spread only; beyond it, the larger of two estimates)
- half_spread, l1 (median size at the best level), vol_1m (median contracts per minute) and sigma_1m (std of
  1-minute price changes) are measured per bucket from recorded data (NQ_BBO, NQ trades volume, MNQX closes).
- book_walk assumes every price level holds l1 contracts, one tick apart: q fills across ceil(q / l1) levels.
- Y = 1.0: square-root impact coefficient (published estimates ~0.5-1; the high end is the conservative choice).
Two views for MNQ because we have no MNQ book data yet:
- "pooled":  q micros = q/10 NQ against the NQ book and NQ volume (MNQ is arbitraged against NQ).
- "mnq_own": q micros against MNQ's own minute volume, square-root law only (conservative if MNQ is thin).
Overnight (outside 09:30-16:00) is not modelled from data: trades there get the most expensive RTH bucket.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

ET = "America/New_York"
TICK = 0.25


def _bucket(index: pd.DatetimeIndex, minutes: int = 30) -> pd.Series:
    et = index.tz_convert(ET)
    m = et.hour * 60 + et.minute
    rth = (m >= 570) & (m < 960)
    b = ((m - 570) // minutes) * minutes + 570
    lab = [f"{x // 60:02d}:{x % 60:02d}" if r else None for x, r in zip(b, rth)]
    return pd.Series(lab, index=index)


def liquidity_profile(book: pd.DataFrame, nq_volume: pd.Series, closes: pd.Series,
                      mnq_volume: pd.Series | None = None, minutes: int = 30) -> pd.DataFrame:
    """Median liquidity per RTH bucket. book: NQ_BBO rows (spread, bid_sz, ask_sz); volumes: contracts per minute;
    closes: 1-minute closes of the traded series (points)."""
    out = pd.DataFrame({
        "half_spread_pts": (book["spread"] / 2).groupby(_bucket(book.index, minutes)).mean(),
        "l1": book[["bid_sz", "ask_sz"]].min(axis=1).groupby(_bucket(book.index, minutes)).median(),
        "vol_1m": nq_volume.groupby(_bucket(nq_volume.index, minutes)).median(),
        "sigma_1m": closes.diff().groupby(_bucket(closes.index, minutes)).std(),
    })
    if mnq_volume is not None:
        out["mnq_vol_1m"] = mnq_volume.groupby(_bucket(mnq_volume.index, minutes)).median()
    return out.dropna(how="all")


def book_walk(q: float, l1: float, tick: float = TICK) -> float:
    """Average points paid beyond the best price when q contracts sweep levels of l1 contracts each."""
    if q <= 0 or l1 <= 0:
        return 0.0
    full, rest = int(q // l1), q - (q // l1) * l1
    paid = sum(i * l1 for i in range(full)) + full * rest
    return tick * paid / q


def cost_per_side(q_nq: float, row: pd.Series, y: float = 1.0, view: str = "pooled", micros: float | None = None) -> float:
    """Points paid per contract on one side (entry or exit), market order, in this bucket."""
    if view == "mnq_own":
        if micros is None or "mnq_vol_1m" not in row:
            raise ValueError("mnq_own view needs micros and mnq_vol_1m")
        return float(row["half_spread_pts"] + y * row["sigma_1m"] * math.sqrt(micros / row["mnq_vol_1m"]))
    impact = y * row["sigma_1m"] * math.sqrt(max(q_nq - row["l1"], 0.0) / row["vol_1m"])
    return float(row["half_spread_pts"] + max(book_walk(q_nq, row["l1"]), impact))


SIZES = {"MNQ x1": ("MNQ", 1), "MNQ x5": ("MNQ", 5), "MNQ x10": ("MNQ", 10), "MNQ x40": ("MNQ", 40),
         "NQ x1": ("NQ", 1), "NQ x5": ("NQ", 5), "NQ x10": ("NQ", 10), "NQ x25": ("NQ", 25), "NQ x50": ("NQ", 50)}


def ladder(profile: pd.DataFrame, sizes: dict = SIZES, y: float = 1.0) -> pd.DataFrame:
    """Round-trip slippage (spread + impact, excluding commission) in points per contract, per size and bucket."""
    rows = {}
    for label, (inst, n) in sizes.items():
        q = n / 10 if inst == "MNQ" else n
        r = {b: 2 * cost_per_side(q, profile.loc[b], y) for b in profile.index}
        if inst == "MNQ" and "mnq_vol_1m" in profile:
            r.update({f"{b} own": 2 * cost_per_side(q, profile.loc[b], y, "mnq_own", n) for b in profile.index})
        rows[label] = r
    return pd.DataFrame(rows).T


def extra_cost_pts(trades: pd.DataFrame, profile: pd.DataFrame, q_nq: float, base_half_spread_pts: float,
                   y: float = 1.0, view: str = "pooled", micros: float | None = None) -> pd.Series:
    """Per-trade extra points (entry + exit) beyond what the backtest already charged (base_half_spread_pts per side).
    trades needs entry_time and exit_time (UTC)."""
    per = {b: cost_per_side(q_nq, profile.loc[b], y, view, micros) for b in profile.index}
    worst = max(per.values())
    e = _bucket(pd.DatetimeIndex(trades["entry_time"])).map(per).fillna(worst).to_numpy(float)
    x = _bucket(pd.DatetimeIndex(trades["exit_time"])).map(per).fillna(worst).to_numpy(float)
    return pd.Series(e + x - 2 * base_half_spread_pts, index=trades.index)


def limits(edge_pts: float, curve: pd.Series) -> dict:
    """curve: extra round-trip points per contract by size (ascending). Largest size where the net edge per contract
    is still >= half the original, and the first size where it is gone."""
    net = edge_pts - curve
    half = [s for s, v in net.items() if v >= edge_pts / 2]
    gone = [s for s, v in net.items() if v <= 0]
    return {"keeps_half_up_to": half[-1] if half else None, "vanishes_at": gone[0] if gone else None}


def min_account(daily_pnl: np.ndarray, horizon: int = 250, n: int = 5000, q: float = 0.99, seed: int = 0) -> float:
    """q-quantile of the worst peak-to-trough drawdown over `horizon` bootstrapped trading days (USD, positive)."""
    rng = np.random.default_rng(seed)
    p = np.asarray(daily_pnl, float)
    k = rng.integers(0, len(p), (n, horizon))
    eq = np.cumsum(p[k], axis=1)
    dd = (np.maximum.accumulate(np.maximum(eq, 0), axis=1) - eq).max(axis=1)
    return float(np.quantile(dd, q))

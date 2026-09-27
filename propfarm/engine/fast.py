"""Compiled (numba) version of engine.backtest.simulate - same fill rules, ~100x faster, plus:
  - trailing stops (`trail` points; the stop ratchets using highs/lows of COMPLETED bars only), and
  - hard time exits (`exit_time`: leave at the open of the first 1m bar at/after this time).
Correctness is pinned by tests that compare it trade-for-trade with the reference Python engine.
"""
from __future__ import annotations

import numba as nb
import numpy as np
import pandas as pd

from ..costs import FuturesCost
from .backtest import ExecConfig, _flat_mask, early_close_bars

KIND = {"market": 0, "stop": 1, "limit": 2}


@nb.njit(cache=True)
def _entries(o, h, l, flat, i0, d, kind, lvl, valid, tick, fill_u, fill_p):
    n = len(o)
    m = len(i0)
    ei = np.full(m, -1, np.int64)
    ep = np.zeros(m)
    for k in range(m):
        s = i0[k]
        if s >= n or flat[s]:
            continue
        if kind[k] == 0:
            ei[k] = s
            ep[k] = o[s]
            continue
        end = min(s + valid[k], n)
        for i in range(s, end):
            if flat[i]:
                break
            if kind[k] == 1:
                if d[k] == 1 and h[i] >= lvl[k]:
                    ei[k] = i; ep[k] = max(o[i], lvl[k]); break
                if d[k] == -1 and l[i] <= lvl[k]:
                    ei[k] = i; ep[k] = min(o[i], lvl[k]); break
            else:
                through = (d[k] == 1 and l[i] <= lvl[k] - tick) or (d[k] == -1 and h[i] >= lvl[k] + tick)
                if through:
                    if fill_u[k] < fill_p:  # queue risk: a traded-through limit may still not fill
                        ei[k] = i
                        ep[k] = min(o[i], lvl[k]) if d[k] == 1 else max(o[i], lvl[k])
                    break
    return ei, ep


@nb.njit(cache=True)
def _manage(o, h, l, c, flat, order, ei, ep, d, stop0, tgt, trail, exit_by, max_hold, tick, kind, grp):
    n = len(o)
    m = len(order)
    out_e = np.full(m, -1, np.int64)
    out_x = np.full(m, -1, np.int64)
    out_px = np.zeros(m)
    out_reason = np.zeros(m, np.int64)  # 1 stop 2 target 3 flat 4 time 5 exit_by
    out_mae = np.zeros(m)
    out_mfe = np.zeros(m)
    out_risk = np.zeros(m)
    busy = -1
    cnt = 0
    used = np.zeros(max(1, grp.max() + 1), np.bool_)   # one-cancels-other groups already taken
    for j in range(m):
        k = order[j]
        e = ei[k]
        if e < 0 or e <= busy:
            continue
        if grp[k] >= 0 and used[grp[k]]:
            continue
        dd = d[k]
        px = ep[k]
        stop = stop0[k]
        risk = (px - stop) * dd
        if risk <= 0 or (tgt[k] - px) * dd <= 0:
            if kind[k] != 1:  # market/limit filled beyond its own stop/target: out at once, costs paid
                busy = e
                if grp[k] >= 0:
                    used[grp[k]] = True
                out_e[cnt] = k; out_x[cnt] = e; out_px[cnt] = px; out_reason[cnt] = 1 if risk <= 0 else 2
                out_mae[cnt] = 0.0; out_mfe[cnt] = 0.0; out_risk[cnt] = max(abs(risk), tick)
                cnt += 1
            continue  # stop entry beyond its stop/target: invalid setup, never placed
        if grp[k] >= 0:
            used[grp[k]] = True
        last = n - 1 if max_hold[k] <= 0 else min(n - 1, e + max_hold[k])
        xb = exit_by[k]
        mae = 0.0
        mfe = 0.0
        best = px
        xi = -1
        xpx = 0.0
        reason = 0
        for i in range(e, last + 1):
            if i > e and flat[i]:
                xi = i; xpx = o[i]; reason = 3; break
            if i > e and xb >= 0 and i >= xb:
                xi = i; xpx = o[i]; reason = 5; break
            lo = l[i]; hi = h[i]
            adv = (px - lo) if dd == 1 else (hi - px)
            fav = (hi - px) if dd == 1 else (px - lo)
            if adv > mae: mae = adv
            if fav > mfe: mfe = fav
            stop_hit = (lo <= stop) if dd == 1 else (hi >= stop)
            tgt_hit = (hi >= tgt[k] + tick) if dd == 1 else (lo <= tgt[k] - tick)
            if stop_hit:
                gap = i > e and ((dd == 1 and o[i] < stop) or (dd == -1 and o[i] > stop))
                xi = i; xpx = o[i] if gap else stop; reason = 1; break
            if tgt_hit and i == e and kind[k] == 2:  # limit fill bar: its extreme may have come BEFORE the fill
                tgt_hit = (c[i] >= tgt[k] + tick) if dd == 1 else (c[i] <= tgt[k] - tick)
            if tgt_hit:
                xi = i; xpx = tgt[k]; reason = 2; break
            if trail[k] > 0:  # ratchet AFTER the bar completes - never uses the bar that could stop us
                if dd == 1:
                    if hi > best: best = hi
                    ns = best - trail[k]
                    if ns > stop: stop = ns
                else:
                    if lo < best: best = lo
                    ns = best + trail[k]
                    if ns < stop: stop = ns
        if xi < 0:
            xi = last; xpx = c[last]; reason = 4
        busy = xi
        out_e[cnt] = k; out_x[cnt] = xi; out_px[cnt] = xpx; out_reason[cnt] = reason
        out_mae[cnt] = mae; out_mfe[cnt] = mfe; out_risk[cnt] = risk
        cnt += 1
    return out_e[:cnt], out_x[:cnt], out_px[:cnt], out_reason[:cnt], out_mae[:cnt], out_mfe[:cnt], out_risk[:cnt]


REASONS = np.array(["", "stop", "target", "flat", "time", "exit_time"], dtype=object)


class Market:
    """Pre-extracted arrays for one instrument so thousands of variants reuse them."""

    def __init__(self, bars_1m: pd.DataFrame, cfg: ExecConfig = ExecConfig(), early_close: pd.DatetimeIndex | None = None):
        self.index = bars_1m.index
        self.o, self.h, self.l, self.c = (bars_1m[k].to_numpy(np.float64) for k in ("open", "high", "low", "close"))
        # exchange calendar (holiday early closes): from this series unless handed the full-history calendar
        self.early_close = early_close_bars(self.index, cfg.flat_et) if early_close is None else early_close
        self.flat = _flat_mask(self.index, cfg.flat_et, self.early_close)
        self.cfg = cfg


def simulate_fast(mkt: Market, signals: pd.DataFrame, cost, seed: int = 0) -> pd.DataFrame:
    """`cost` is either a legacy FuturesCost (flat per-side cost) or a lab.execution.ExecutionModel
    (order-type/session-aware costs, latency, limit fill probability, gross/net breakdown)."""
    from ..lab.execution import ExecutionModel
    cfg = mkt.cfg
    is_exec = isinstance(cost, ExecutionModel)
    base_cols = ["entry_time", "exit_time", "direction", "entry_price", "exit_price", "stop", "target", "qty",
                 "entry_kind", "exit_reason", "mae_pts", "mfe_pts", "risk_pts"]
    if signals.empty:
        extra = ["gross_pnl", "spread_slip", "commission", "costs", "net_pnl", "R", "mae_usd"]
        return pd.DataFrame(columns=base_cols + extra)
    idx = mkt.index
    m = len(signals)
    i0 = idx.searchsorted(signals.index, side="left").astype(np.int64)
    if is_exec and cost.latency_bars:
        i0 = i0 + cost.latency_bars
    # an order only works inside its own session: no bar left that session (e.g. no cash session) -> never fills
    from ..data.sessions import trading_day
    ok = i0 < len(idx)
    same = np.zeros(len(i0), bool)
    if ok.any():
        same[ok] = np.asarray(trading_day(idx[i0[ok]])) == np.asarray(trading_day(pd.DatetimeIndex(signals.index[ok])))
    i0 = np.where(same, i0, len(idx)).astype(np.int64)
    d = signals["direction"].to_numpy(np.int64)
    kinds = signals["entry"].fillna("market").to_numpy().astype(object) if "entry" in signals else np.array(["market"] * m, dtype=object)
    kind = pd.Series(kinds).map(KIND).to_numpy(np.int64)
    lvl = signals["entry_level"].astype(float).fillna(0).to_numpy() if "entry_level" in signals else np.zeros(m)
    valid = (signals["valid_bars"].astype(float).fillna(cfg.valid_bars).to_numpy(np.int64) if "valid_bars" in signals
             else np.full(m, cfg.valid_bars, np.int64))
    stop = signals["stop"].to_numpy(np.float64)
    tgt = signals["target"].to_numpy(np.float64)
    trail = signals["trail"].astype(float).fillna(0).to_numpy(np.float64) if "trail" in signals else np.zeros(m)
    if "exit_time" in signals and signals["exit_time"].notna().any():
        et = pd.DatetimeIndex(pd.to_datetime(signals["exit_time"], utc=True))
        xb = np.where(et.isna(), -1, idx.searchsorted(et, side="left")).astype(np.int64)
    else:
        xb = np.full(m, -1, np.int64)
    mh = np.full(m, -1 if cfg.max_hold_min is None else cfg.max_hold_min, np.int64)
    if "max_hold" in signals:
        mh = signals["max_hold"].astype(float).fillna(-1).to_numpy(np.int64)
    grp = (signals["oco"].astype(float).fillna(-1).to_numpy(np.int64) if "oco" in signals else np.full(m, -1, np.int64))
    tick = cost.tick_size
    fill_p = cost.limit_fill_prob if is_exec else 1.0
    fill_u = np.random.default_rng(seed).random(m)
    ei, ep = _entries(mkt.o, mkt.h, mkt.l, mkt.flat, i0, d, kind, lvl, valid, tick, fill_u, fill_p)
    order = np.argsort(np.where(ei < 0, np.iinfo(np.int64).max, ei), kind="stable")
    k, xi, xpx, rs, mae, mfe, risk = _manage(mkt.o, mkt.h, mkt.l, mkt.c, mkt.flat, order, ei, ep, d, stop, tgt,
                                               trail, xb, mh, tick, kind, grp)
    t = pd.DataFrame({
        "entry_time": idx[ei[k]], "exit_time": idx[xi], "direction": d[k], "entry_price": ep[k],
        "exit_price": xpx, "stop": stop[k], "target": tgt[k], "qty": cfg.qty, "entry_kind": kinds[k],
        "exit_reason": REASONS[rs], "mae_pts": mae, "mfe_pts": mfe, "risk_pts": risk,
    })
    if t.empty:
        return simulate_fast(mkt, signals.iloc[:0], cost)
    if is_exec:
        return cost.apply(t)
    t = cost.apply(t)
    t["R"] = t["net_pnl"] / (t["risk_pts"] * cost.point_value * t["qty"])
    t["mae_usd"] = t["mae_pts"] * cost.point_value * t["qty"] + cost.per_side * t["qty"]
    return t

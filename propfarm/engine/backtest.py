"""Trade simulator on 1-minute bars. Conservative by design:

- Signals are produced on a higher timeframe bar CLOSE; execution starts on the first 1m bar after that close.
- Market entries fill at that 1m bar's open. Stop entries fill at the trigger level, or the open if price gapped
  through it, and are only valid for `valid_bars` 1m bars.
- If stop and target are both touched inside the same 1m bar, the STOP is assumed to fill first.
- Limit targets need price to trade 1 tick THROUGH the target (a touch is not a fill).
- Everything is flat at `flat_et` (US/Eastern) each day - prop firms don't allow holding through the close.
- One position at a time; signals arriving while in a trade are skipped.
Costs (commission + slippage) are applied afterwards by propfarm.costs.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from ..costs import FuturesCost
from ..data.sessions import ET


@dataclass(frozen=True)
class ExecConfig:
    valid_bars: int = 15          # life of a stop-entry order, in 1m bars
    flat_et: str = "16:50"        # force-flat time each session (ET)
    max_hold_min: int | None = None
    qty: int = 1


def _flat_mask(index: pd.DatetimeIndex, flat_et: str) -> np.ndarray:
    """True on 1m bars at/after the daily flat time and before the 18:00 ET reopen."""
    et = index.tz_convert(ET)
    h, m = map(int, flat_et.split(":"))
    mins = et.hour * 60 + et.minute
    return (mins >= h * 60 + m) & (mins < 18 * 60)


def _find_entry(s, d: int, i0: int, n: int, o, h, l, flat, tick: float, valid: int):
    kind = s.get("entry", "market")
    if kind == "market":
        return i0, o[i0]
    lvl = float(s["entry_level"])
    for i in range(i0, min(i0 + valid, n)):
        if flat[i]:
            return None
        if kind == "stop":
            if (d == 1 and h[i] >= lvl) or (d == -1 and l[i] <= lvl):
                return i, (max(o[i], lvl) if d == 1 else min(o[i], lvl))
        elif kind == "limit":  # needs a trade 1 tick through the level; gap-through fills at the (better) open
            if (d == 1 and l[i] <= lvl - tick) or (d == -1 and h[i] >= lvl + tick):
                return i, (min(o[i], lvl) if d == 1 else max(o[i], lvl))
        else:
            raise ValueError(f"unknown entry type {kind}")
    return None


def simulate(bars_1m: pd.DataFrame, signals: pd.DataFrame, cost: FuturesCost, cfg: ExecConfig = ExecConfig()) -> pd.DataFrame:
    """signals: index = signal time (bar CLOSE time, UTC); columns direction(+1/-1), stop, target,
    entry ('market' | 'stop' | 'limit'), entry_level (stop/limit), optional valid_bars.
    Orders are resolved in the order they would actually FILL; one position at a time."""
    cols = ["entry_time", "exit_time", "direction", "entry_price", "exit_price", "stop", "target", "qty",
            "exit_reason", "mae_pts", "mfe_pts", "risk_pts"]
    if signals.empty:
        return pd.DataFrame(columns=cols + ["gross_pnl", "net_pnl", "costs", "R"])
    idx = bars_1m.index
    o, h, l, c = (bars_1m[k].to_numpy() for k in ("open", "high", "low", "close"))
    flat = _flat_mask(idx, cfg.flat_et)
    tick = cost.tick_size
    starts = idx.searchsorted(signals.index, side="left")  # first 1m bar opening at/after signal close
    n = len(idx)
    # Phase 1: where would each order fill (independently)?
    cands = []
    for (_, s), i0 in zip(signals.iterrows(), starts):
        if i0 >= n or flat[i0]:
            continue
        d = int(s["direction"])
        valid = int(s["valid_bars"]) if "valid_bars" in s and pd.notna(s["valid_bars"]) else cfg.valid_bars
        e = _find_entry(s, d, i0, n, o, h, l, flat, tick, valid)
        if e is not None:
            cands.append((e[0], e[1], d, float(s["stop"]), float(s["target"])))
    cands.sort(key=lambda x: x[0])
    # Phase 2: take fills in time order, skipping any that arrive while a position is open.
    out = []
    busy_until = -1
    for entry_i, entry_px, d, stop, target in cands:
        if entry_i <= busy_until:
            continue
        risk = (entry_px - stop) * d
        if risk <= 0 or (target - entry_px) * d <= 0:
            continue  # gapped past stop/target before entry: invalid setup
        exit_i, exit_px, reason = None, None, None
        mae = mfe = 0.0
        last = n - 1 if cfg.max_hold_min is None else min(n - 1, entry_i + cfg.max_hold_min)
        for i in range(entry_i, last + 1):
            if i > entry_i and flat[i]:
                exit_i, exit_px, reason = i, o[i], "flat"
                break
            lo, hi = l[i], h[i]
            adverse = (entry_px - lo) if d == 1 else (hi - entry_px)
            favorable = (hi - entry_px) if d == 1 else (entry_px - lo)
            mae, mfe = max(mae, adverse), max(mfe, favorable)
            stop_hit = lo <= stop if d == 1 else hi >= stop
            tgt_hit = hi >= target + tick if d == 1 else lo <= target - tick
            if stop_hit:  # stop first when both are touched in the same bar
                gap_px = o[i] if (i > entry_i and ((d == 1 and o[i] < stop) or (d == -1 and o[i] > stop))) else stop
                exit_i, exit_px, reason = i, gap_px, "stop"
                break
            if tgt_hit:
                exit_i, exit_px, reason = i, target, "target"
                break
        if exit_i is None:
            exit_i, exit_px, reason = last, c[last], "time"
        busy_until = exit_i
        out.append([idx[entry_i], idx[exit_i], d, entry_px, exit_px, stop, target, cfg.qty, reason,
                    mae, mfe, risk])
    t = pd.DataFrame(out, columns=cols)
    if t.empty:
        return t.assign(gross_pnl=[], net_pnl=[], costs=[], R=[])
    t = cost.apply(t)
    t["R"] = t["net_pnl"] / (t["risk_pts"] * cost.point_value * t["qty"])
    t["mae_usd"] = t["mae_pts"] * cost.point_value * t["qty"] + cost.per_side * t["qty"]
    return t

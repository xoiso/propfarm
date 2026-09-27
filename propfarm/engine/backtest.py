"""Trade simulator on 1-minute bars. Conservative by design:

- Signals are produced on a higher timeframe bar CLOSE; execution starts on the first 1m bar after that close.
- Market entries fill at that 1m bar's open. Stop entries fill at the trigger level, or the open if price gapped
  through it, and are only valid for `valid_bars` 1m bars.
- If stop and target are both touched inside the same 1m bar, the STOP is assumed to fill first.
- Limit targets need price to trade 1 tick THROUGH the target (a touch is not a fill).
- Everything is flat at `flat_et` (US/Eastern) each day - Lucid auto-liquidates at 16:45 ET, so we leave at the
  open of the 16:44 bar - and before any EARLY close (holiday half-days), per the exchange calendar.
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
    flat_et: str = "16:44"        # force-flat time each session (ET); Lucid auto-flat is 16:45
    max_hold_min: int | None = None
    qty: int = 1


def early_close_bars(index: pd.DatetimeIndex, flat_et: str = "16:44") -> pd.DatetimeIndex:
    """Last 1m bar of every session that ended EARLY (holiday half-days, e.g. 13:00/13:15 ET, or any halt that
    runs into the next trading day): a gap of more than 60 min after which the CME trading day has changed, starting
    before the normal flat time (measured in minutes since the 18:00 ET session start). Only bar TIMESTAMPS are used
    - the exchange calendar, published in advance, not price information. Compute it once on the full series and
    pass it on (see Market) so truncated copies of the data still know the calendar."""
    if len(index) < 2:
        return index[:0]
    from ..data.sessions import trading_day
    et = index.tz_convert(ET)
    h, m = map(int, flat_et.split(":"))
    sess_min = (et.hour * 60 + et.minute + 6 * 60) % (24 * 60)          # 18:00 ET -> 0
    flat_sess = (h * 60 + m + 6 * 60) % (24 * 60)
    td = np.asarray(trading_day(index))
    gap = (index[1:] - index[:-1]) > pd.Timedelta(minutes=60)
    return index[:-1][gap & (td[1:] != td[:-1]) & (sess_min[:-1] < flat_sess)]


def _flat_mask(index: pd.DatetimeIndex, flat_et: str, early: pd.DatetimeIndex | None = None) -> np.ndarray:
    """True on 1m bars at/after the daily flat time and before the 18:00 ET reopen, and on the last bar before an
    early close. A position is closed at the OPEN of the first flat bar; no order can fill on a flat bar."""
    et = index.tz_convert(ET)
    h, m = map(int, flat_et.split(":"))
    mins = et.hour * 60 + et.minute
    early = early_close_bars(index, flat_et) if early is None else early
    return ((mins >= h * 60 + m) & (mins < 18 * 60)) | index.isin(early)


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
    from ..data.sessions import trading_day
    sig_td = np.asarray(trading_day(pd.DatetimeIndex(signals.index)))
    # Phase 1: where would each order fill (independently)?
    cands = []
    for (_, s), i0, std in zip(signals.iterrows(), starts, sig_td):
        if i0 >= n or flat[i0]:
            continue
        if np.asarray(trading_day(idx[i0:i0 + 1]))[0] != std:
            continue  # no bar left in the signal's own session (e.g. no cash session that day): order never works
        grp = int(s["oco"]) if "oco" in s and pd.notna(s["oco"]) else -1
        d = int(s["direction"])
        valid = int(s["valid_bars"]) if "valid_bars" in s and pd.notna(s["valid_bars"]) else cfg.valid_bars
        e = _find_entry(s, d, i0, n, o, h, l, flat, tick, valid)
        if e is not None:
            cands.append((e[0], e[1], d, float(s["stop"]), float(s["target"]), s.get("entry", "market"), grp))
    cands.sort(key=lambda x: x[0])
    used_groups: set[int] = set()   # one-cancels-other: the first order of a group to be TAKEN cancels the rest
    # Phase 2: take fills in time order, skipping any that arrive while a position is open.
    out = []
    busy_until = -1
    for entry_i, entry_px, d, stop, target, kind, grp in cands:
        if entry_i <= busy_until or grp in used_groups:
            continue
        risk = (entry_px - stop) * d
        if risk <= 0 or (target - entry_px) * d <= 0:
            if kind != "stop":   # market/limit filled beyond its own stop/target: out at once, costs paid
                busy_until = entry_i
                if grp >= 0:
                    used_groups.add(grp)
                out.append([idx[entry_i], idx[entry_i], d, entry_px, entry_px, stop, target, cfg.qty,
                            "stop" if risk <= 0 else "target", 0.0, 0.0, max(abs(risk), tick)])
            continue  # stop entry beyond its stop/target: invalid setup, never placed
        if grp >= 0:
            used_groups.add(grp)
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
            if tgt_hit and i == entry_i and kind == "limit":   # the bar's extreme may have come BEFORE the fill
                tgt_hit = c[i] >= target + tick if d == 1 else c[i] <= target - tick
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

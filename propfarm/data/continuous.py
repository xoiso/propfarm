"""Build a continuous, back-adjusted futures series from individual contracts.

Why: naive continuous series (e.g. vendor front-month stitching without adjustment) jump at each roll.
Those jumps are fake price moves that trend/breakout backtests can "trade". We roll on volume and
back-adjust by the price DIFFERENCE between the two contracts at the same timestamp, so point moves
(and therefore futures $ P&L) are exact everywhere; the most recent contract keeps raw prices.
"""
from __future__ import annotations

import logging
import re

import numpy as np
import pandas as pd

from .sessions import trading_day

log = logging.getLogger(__name__)
MONTHS = "FGHJKMNQUVXZ"


def _expiry_key(contract: str, root: str, ref_year: int) -> tuple[int, int]:
    m = re.fullmatch(rf"{re.escape(root)}([{MONTHS}])(\d{{1,2}})", contract)
    if not m:
        raise ValueError(contract)
    mon, yr = MONTHS.index(m.group(1)) + 1, m.group(2)
    if len(yr) == 2:
        return 2000 + int(yr), mon
    y = (ref_year // 10) * 10 + int(yr)
    if y < ref_year - 1:  # single digit wrapped into next decade
        y += 10
    return y, mon


def outrights(raw: pd.DataFrame, root: str) -> pd.DataFrame:
    """Keep only outright contracts of `root` (drops spreads like 'MNQZ5-MNQH6' and other roots)."""
    pat = re.compile(rf"^{re.escape(root)}[{MONTHS}]\d{{1,2}}$")
    return raw[raw["symbol"].astype(str).str.match(pat)]


def build_continuous(raw: pd.DataFrame, root: str) -> pd.DataFrame:
    """raw: index ts (UTC), columns symbol, open, high, low, close, volume (all contracts of root)."""
    raw = outrights(raw, root).copy()
    if raw.empty:
        raise ValueError(f"No outright {root} contracts in input")
    raw["tday"] = trading_day(raw.index)
    ref_year = int(raw.index[0].year)
    key = {s: _expiry_key(s, root, ref_year) for s in raw["symbol"].unique()}

    vol = raw.groupby(["tday", "symbol"])["volume"].sum().unstack(fill_value=0)
    days = vol.index
    # Decide front contract per day using only information available at the prior day's close.
    front: dict[pd.Timestamp, str] = {}
    current = vol.iloc[0].idxmax()
    for i, d in enumerate(days):
        front[d] = current
        row = vol.loc[d]
        later = [s for s in row.index if key[s] > key[current] and row[s] > row[current]]
        if later:
            current = min(later, key=lambda s: key[s])  # next contract in line with more volume
    sel = raw[raw["symbol"] == raw["tday"].map(front)].drop(columns="tday")

    # Back-adjust at each roll.
    seq = pd.Series(front)
    rolls = seq[seq != seq.shift()].index[1:]
    adj = pd.Series(0.0, index=sel.index)
    notes = []
    for rd in rolls:
        new, old = front[rd], front[days[days.get_loc(rd) - 1]]
        prev_day = days[days.get_loc(rd) - 1]
        o = raw[(raw["symbol"] == old) & (trading_day(raw.index) == prev_day)]["close"]
        n = raw[(raw["symbol"] == new) & (trading_day(raw.index) == prev_day)]["close"]
        common = o.index.intersection(n.index)
        if len(common):
            diff = float(n.loc[common[-1]] - o.loc[common[-1]])
        else:
            diff = float(n.iloc[-1] - o.iloc[-1]) if len(n) and len(o) else 0.0
            log.warning("Roll %s->%s on %s: no common bar, used last closes (diff=%.2f)", old, new, rd.date(), diff)
        adj[sel.index < sel.index[sel["symbol"] == new][0]] += diff
        notes.append((rd, old, new, diff))
    out = sel.copy()
    for c in ("open", "high", "low", "close"):
        out[c] = out[c] + adj
    out = out.rename(columns={"symbol": "contract"})
    out["adj"] = adj
    out["roll"] = out["contract"] != out["contract"].shift()
    out.iloc[0, out.columns.get_loc("roll")] = False
    out.attrs["rolls"] = notes
    out.attrs["roll_resid"] = roll_residuals(out, raw)
    return out[["open", "high", "low", "close", "volume", "contract", "adj", "roll"]]


def roll_residuals(cont: pd.DataFrame, raw: pd.DataFrame) -> list[tuple[pd.Timestamp, float]]:
    """Exact adjustment check. Across each roll bar, the continuous series must move exactly as the NEW contract
    itself moved between the same two timestamps (so a real weekend gap passes and a missing adjustment - which adds
    the whole calendar spread - does not). Residual in index points; ~0 when the adjustment is right."""
    out = []
    pos = np.flatnonzero(cont["roll"].to_numpy())
    for i in pos:
        t0, t1 = cont.index[i - 1], cont.index[i]
        new = raw[raw["symbol"] == cont["contract"].iloc[i]]["close"]
        before = new[new.index <= t0]
        if t1 not in new.index or before.empty:
            continue
        own = float(new.loc[t1] - before.iloc[-1])
        out.append((t1, float(cont["close"].iloc[i] - cont["close"].iloc[i - 1]) - own))
    return out

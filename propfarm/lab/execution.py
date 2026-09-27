"""Execution/cost model: turns reference fills into net P&L with an explicit cost breakdown.

gross_pnl  = P&L at the engine's reference fill prices (no costs at all)
spread     = half the bid-ask on every market/stop order (wider overnight)
slippage   = extra ticks on stop orders (entries and stop-losses) and market orders per config
commission = per side per contract
net_pnl    = gross - spread - slippage - commission
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from ..data.sessions import ET

CFG = Path(__file__).resolve().parents[2] / "config" / "execution.yaml"
INSTR = Path(__file__).resolve().parents[2] / "config" / "instruments.yaml"


@dataclass(frozen=True)
class ExecutionModel:
    symbol: str
    tick_size: float
    tick_value: float
    commission_per_side: float
    spread_rth: float
    spread_eth: float
    slip_market: float
    slip_stop: float
    slip_limit: float
    latency_bars: int = 0
    limit_fill_prob: float = 1.0
    stress_multiplier: float = 1.5

    @classmethod
    def load(cls, symbol: str, path: Path = CFG) -> "ExecutionModel":
        c = yaml.safe_load(path.read_text())
        e = c[symbol]
        e = c[e["alias"]] if "alias" in e else e                  # e.g. MNQX (spliced history) trades as MNQ
        allins = yaml.safe_load(INSTR.read_text())["futures"]
        ins = allins[symbol]
        ins = allins[ins["alias"]] if "alias" in ins else ins
        return cls(symbol, ins["tick_size"], ins["tick_value"], e["commission_per_side"],
                   e["spread_ticks"]["rth"], e["spread_ticks"]["eth"], e["extra_slippage_ticks"]["market"],
                   e["extra_slippage_ticks"]["stop"], e["extra_slippage_ticks"]["limit"],
                   int(e.get("latency_bars", 0)), float(e.get("limit_fill_prob", 1.0)), float(c.get("stress_multiplier", 1.5)))

    @property
    def point_value(self) -> float:
        return self.tick_value / self.tick_size

    def _side_ticks(self, times: pd.Series, kind: np.ndarray) -> np.ndarray:
        et = pd.DatetimeIndex(times).tz_convert(ET)
        m = et.hour * 60 + et.minute
        rth = (m >= 570) & (m < 960)
        half = np.where(rth, self.spread_rth, self.spread_eth) / 2
        slip = np.select([kind == "stop", kind == "limit"], [self.slip_stop, self.slip_limit], self.slip_market)
        return np.where(kind == "limit", 0.0, half) + slip

    def apply(self, t: pd.DataFrame, mult: float = 1.0) -> pd.DataFrame:
        """t needs entry_time, exit_time, direction, entry_price, exit_price, qty, entry_kind, exit_reason."""
        t = t.copy()
        if t.empty:
            for c in ("gross_pnl", "spread_slip", "commission", "costs", "net_pnl"):
                t[c] = []
            return t
        q = t["qty"].to_numpy()
        d = t["direction"].to_numpy()
        ek = t["entry_kind"].to_numpy().astype(object)
        xk = np.select([t["exit_reason"] == "stop", t["exit_reason"] == "target"], ["stop", "limit"], "market").astype(object)
        ticks = self._side_ticks(t["entry_time"], ek) + self._side_ticks(t["exit_time"], xk)
        t["gross_pnl"] = (t["exit_price"] - t["entry_price"]) * d * q * self.point_value
        t["spread_slip"] = ticks * self.tick_value * q * mult
        t["commission"] = 2 * self.commission_per_side * q * mult
        t["costs"] = t["spread_slip"] + t["commission"]
        t["net_pnl"] = t["gross_pnl"] - t["costs"]
        risk_usd = t["risk_pts"] * self.point_value * q
        t["R"] = t["net_pnl"] / risk_usd
        t["mae_usd"] = t["mae_pts"] * self.point_value * q + t["costs"] / 2
        return t

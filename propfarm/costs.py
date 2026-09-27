"""Cost model. Every backtest trade must pass through here; a result without costs is invalid.

Futures: per side = commission + slippage_ticks * tick_value (per contract).
Crypto:  per side = (fee_bps + slippage_bps) of notional, plus funding while held (perps).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

CONFIG = Path(__file__).resolve().parent.parent / "config" / "instruments.yaml"


@dataclass(frozen=True)
class FuturesCost:
    symbol: str
    tick_size: float
    tick_value: float
    commission: float  # per side, per contract, USD
    slippage_ticks: float  # per side

    @property
    def point_value(self) -> float:
        return self.tick_value / self.tick_size

    @property
    def per_side(self) -> float:
        """USD cost of one side for one contract (commission + slippage)."""
        return self.commission + self.slippage_ticks * self.tick_value

    @property
    def round_turn(self) -> float:
        return 2 * self.per_side

    def fill(self, price: np.ndarray | float, direction: np.ndarray | int, is_entry: bool) -> np.ndarray | float:
        """Price after adverse slippage. direction: +1 long, -1 short."""
        adverse = np.asarray(direction) * (1 if is_entry else -1)
        return price + adverse * self.slippage_ticks * self.tick_size

    def apply(self, trades: pd.DataFrame) -> pd.DataFrame:
        """Add cost columns to a trades frame.

        Needs: entry_price, exit_price, direction (+1/-1), qty (contracts).
        Adds: gross_pnl, costs, net_pnl (USD). Slippage is applied to prices, commission as cash.
        """
        t = trades.copy()
        d = t["direction"].to_numpy()
        entry = self.fill(t["entry_price"].to_numpy(), d, True)
        exit_ = self.fill(t["exit_price"].to_numpy(), d, False)
        q = t["qty"].to_numpy()
        t["gross_pnl"] = (t["exit_price"] - t["entry_price"]) * d * q * self.point_value
        t["net_pnl"] = (exit_ - entry) * d * q * self.point_value - 2 * self.commission * q
        t["costs"] = t["gross_pnl"] - t["net_pnl"]
        return t


@dataclass(frozen=True)
class CryptoCost:
    symbol: str
    fee_bps: float
    slippage_bps: float

    def apply(self, trades: pd.DataFrame, funding: pd.Series | None = None) -> pd.DataFrame:
        """Needs entry_price, exit_price, direction, qty (units), entry_time, exit_time.

        funding: per-period funding rate series (decimal, positive = longs pay), indexed by settlement time.
        """
        t = trades.copy()
        d = t["direction"].to_numpy()
        slip = self.slippage_bps / 1e4
        entry = t["entry_price"].to_numpy() * (1 + d * slip)
        exit_ = t["exit_price"].to_numpy() * (1 - d * slip)
        q = t["qty"].to_numpy()
        fees = (entry + exit_) * q * self.fee_bps / 1e4
        t["gross_pnl"] = (t["exit_price"] - t["entry_price"]) * d * q
        fund = np.zeros(len(t))
        if funding is not None and len(t):
            for i, (a, b) in enumerate(zip(t["entry_time"], t["exit_time"])):
                rate = funding.loc[(funding.index > a) & (funding.index <= b)].sum()
                fund[i] = rate * d[i] * entry[i] * q[i]  # longs pay positive funding
        t["funding"] = fund
        t["net_pnl"] = (exit_ - entry) * d * q - fees - fund
        t["costs"] = t["gross_pnl"] - t["net_pnl"]
        return t


def load_cost(symbol: str, path: Path = CONFIG) -> FuturesCost | CryptoCost:
    cfg = yaml.safe_load(path.read_text())
    if symbol in cfg.get("futures", {}):
        c = cfg["futures"][symbol]
        c = cfg["futures"][c["alias"]] if "alias" in c else c
        return FuturesCost(symbol, c["tick_size"], c["tick_value"], c["commission"], c["slippage_ticks"])
    if symbol in cfg.get("crypto", {}):
        c = cfg["crypto"][symbol]
        return CryptoCost(symbol, c["fee_bps"], c["slippage_bps"])
    raise KeyError(f"No cost model for {symbol}; add it to {path}")

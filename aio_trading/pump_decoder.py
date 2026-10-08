"""Pump.fun bonding curve math — exact constant-product, no DEX assumptions."""

import base64
import struct
import time
from dataclasses import dataclass
from typing import Optional

import httpx

from config import HELIUS_RPC_URL

# Pump.fun virtual reserve constants (lamports / tokens)
VIRTUAL_SOL_RESERVES = 30_000_000_000    # 30 SOL in lamports
VIRTUAL_TOKEN_RESERVES = 1_073_000_000_000_000  # 1.073B tokens * 1e6 decimals
TOTAL_SUPPLY = 1_000_000_000_000_000     # 1B tokens * 1e6 decimals
PUMP_DECIMALS = 6

# Curve account discriminator (first 8 bytes)
CURVE_DISCRIMINATOR = b"\x17\xb7\xf8\x37\x60\xd8\xac\x60"


@dataclass
class CurveState:
    virtual_token_reserves: int   # tokens * 1e6
    virtual_sol_reserves: int     # lamports
    real_token_reserves: int
    real_sol_reserves: int
    token_total_supply: int
    complete: bool                # migrated to Raydium

    @property
    def progress(self) -> float:
        """Fraction of the bonding curve filled (0..1)."""
        if self.token_total_supply == 0:
            return 0.0
        sold = self.token_total_supply - self.virtual_token_reserves
        return max(0.0, min(1.0, sold / self.token_total_supply))

    def buy_quote(self, sol_lamports: int) -> int:
        """Tokens out for a given SOL input (lamports). Constant-product."""
        if sol_lamports <= 0 or self.complete:
            return 0
        k = self.virtual_sol_reserves * self.virtual_token_reserves
        new_sol = self.virtual_sol_reserves + sol_lamports
        new_tokens = k // new_sol
        return self.virtual_token_reserves - new_tokens

    def sell_quote(self, token_amount: int) -> int:
        """SOL out (lamports) for a given token input. Constant-product."""
        if token_amount <= 0 or self.complete:
            return 0
        k = self.virtual_sol_reserves * self.virtual_token_reserves
        new_tokens = self.virtual_token_reserves + token_amount
        new_sol = k // new_tokens
        return self.virtual_sol_reserves - new_sol

    def capacity_usd(self, sol_price_usd: float, max_slippage: float) -> float:
        """Max position size (USD) that stays within slippage limit. Binary search."""
        lo, hi = 0, self.virtual_sol_reserves
        for _ in range(40):
            mid = (lo + hi) // 2
            out = self.buy_quote(mid)
            if out == 0:
                hi = mid
                continue
            fair = self.virtual_token_reserves * mid // self.virtual_sol_reserves
            slip = (fair - out) / fair if fair > 0 else 1.0
            if slip <= max_slippage:
                lo = mid
            else:
                hi = mid
        return (lo / 1e9) * sol_price_usd


def decode_curve_account(data_b64: str) -> Optional[CurveState]:
    """Parse raw base64 curve account data."""
    try:
        raw = base64.b64decode(data_b64)
        if len(raw) < 8 + 5 * 8 + 1:
            return None
        offset = 8  # skip discriminator
        (
            virtual_token_reserves,
            virtual_sol_reserves,
            real_token_reserves,
            real_sol_reserves,
            token_total_supply,
        ) = struct.unpack_from("<QQQQQ", raw, offset)
        complete = bool(raw[offset + 40])
        return CurveState(
            virtual_token_reserves=virtual_token_reserves,
            virtual_sol_reserves=virtual_sol_reserves,
            real_token_reserves=real_token_reserves,
            real_sol_reserves=real_sol_reserves,
            token_total_supply=token_total_supply,
            complete=complete,
        )
    except Exception:
        return None


async def fetch_curve_state(curve_address: str) -> Optional[CurveState]:
    """Pull live curve account from Helius RPC."""
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "getAccountInfo",
        "params": [
            curve_address,
            {"encoding": "base64", "commitment": "confirmed"},
        ],
    }
    async with httpx.AsyncClient(timeout=5.0) as client:
        resp = await client.post(HELIUS_RPC_URL, json=payload)
        result = resp.json().get("result", {})
        value = result.get("value") if result else None
        if not value:
            return None
        data_list = value.get("data", [])
        if not data_list:
            return None
        return decode_curve_account(data_list[0])

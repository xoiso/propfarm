"""
Market evaluation agent: pump-native curve checks, capacity, slippage, momentum.
"""

import time
from dataclasses import dataclass
from typing import Optional

import httpx

from config import (
    JUPITER_PRICE_URL,
    MAX_SLIPPAGE_PCT,
    SIZE_MICRO,
    SIZE_SMALL,
    SOL_PRICE_CACHE_TTL_S,
)
from pump_decoder import CurveState, fetch_curve_state


@dataclass
class MarketResult:
    score: float = 0.0
    capacity_usd: float = 0.0
    slippage_at_micro: float = 0.0
    slippage_at_small: float = 0.0
    slippage_at_position: float = 0.0
    market_cap_usd: float = 0.0
    curve_progress: float = 0.0
    momentum_score: float = 0.0
    sol_price: float = 0.0
    reject_reason: str = ""


_sol_price_cache: dict = {"price": 0.0, "ts": 0}


async def _get_sol_price() -> float:
    if time.time() - _sol_price_cache["ts"] < SOL_PRICE_CACHE_TTL_S:
        return _sol_price_cache["price"]
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(
                JUPITER_PRICE_URL,
                params={"ids": "So11111111111111111111111111111111111111112"},
            )
            data = resp.json()
            price = float(data["data"]["So11111111111111111111111111111111111111112"]["price"])
            _sol_price_cache["price"] = price
            _sol_price_cache["ts"] = time.time()
            return price
    except Exception:
        return _sol_price_cache.get("price", 150.0)  # fallback


def _slippage_at_size(state: CurveState, sol_amount_usd: float, sol_price: float) -> float:
    sol_lamports = int(sol_amount_usd / sol_price * 1e9)
    tokens_out = state.buy_quote(sol_lamports)
    if tokens_out <= 0:
        return 1.0
    fair = state.virtual_token_reserves * sol_lamports // max(1, state.virtual_sol_reserves)
    return (fair - tokens_out) / fair if fair > 0 else 1.0


async def evaluate(
    mint: str,
    curve_address: str,
    position_size_usd: float,
) -> MarketResult:
    result = MarketResult()

    sol_price = await _get_sol_price()
    result.sol_price = sol_price

    state = await fetch_curve_state(curve_address)
    if state is None:
        result.reject_reason = "curve not found"
        return result

    if state.complete:
        result.reject_reason = "curve already migrated"
        return result

    result.curve_progress = state.progress
    result.capacity_usd = state.capacity_usd(sol_price, MAX_SLIPPAGE_PCT)

    # Market cap estimate: tokens sold * current price per token
    virtual_token_price_usd = (
        (state.virtual_sol_reserves / 1e9 * sol_price)
        / (state.virtual_token_reserves / 1e6)
        if state.virtual_token_reserves > 0
        else 0.0
    )
    tokens_in_supply = 1_000_000_000  # 1B
    result.market_cap_usd = virtual_token_price_usd * tokens_in_supply

    # Slippage at key sizes
    result.slippage_at_micro = _slippage_at_size(state, SIZE_MICRO, sol_price)
    result.slippage_at_small = _slippage_at_size(state, SIZE_SMALL, sol_price)
    result.slippage_at_position = _slippage_at_size(state, position_size_usd, sol_price)

    if result.slippage_at_position > MAX_SLIPPAGE_PCT:
        result.reject_reason = f"slippage {result.slippage_at_position:.1%} > max"
        return result

    # Momentum: faster progress = more buyers = higher momentum
    # Progress 0..0.1 = low, 0.1..0.3 = moderate, 0.3+ = hot
    progress = state.progress
    if progress < 0.05:
        momentum = 0.3
    elif progress < 0.15:
        momentum = 0.55
    elif progress < 0.30:
        momentum = 0.75
    elif progress < 0.60:
        momentum = 0.85
    else:
        momentum = 0.60  # late = worse odds

    result.momentum_score = momentum

    # Composite market score
    slippage_penalty = result.slippage_at_position * 2.0
    result.score = max(0.0, min(1.0, momentum - slippage_penalty + 0.1))

    return result

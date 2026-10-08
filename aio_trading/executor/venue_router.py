"""
Venue router: given mint + side + notional, return best venue + quote.

Venues evaluated:
  PUMP_CURVE  — direct bonding curve (our pump_decoder math)
  PUMP_SWAP   — Pump.fun's own swap endpoint
  RAYDIUM     — Raydium swap quote API
  METEORA     — Meteora DLMM quote API

Scores by: net_out, fees, latency_estimate, failure_rate.
"""

import asyncio
import time
from dataclasses import dataclass, field
from typing import Optional

import httpx

from config import HELIUS_RPC_URL, MAX_SLIPPAGE_PCT


@dataclass
class VenueQuote:
    venue: str
    expected_out: float      # tokens (buy) or SOL (sell)
    fees_usd: float
    slippage_pct: float
    confidence: float        # 0..1 (0 = stale/estimated)
    rpc_url: str
    raw: dict = field(default_factory=dict)


# Per-venue historic failure rates (updated at runtime)
_failure_rates: dict[str, float] = {
    "PUMP_CURVE": 0.02,
    "PUMP_SWAP": 0.05,
    "RAYDIUM": 0.08,
    "METEORA": 0.10,
}

JUPITER_QUOTE_URL = "https://quote-api.jup.ag/v6/quote"
RAYDIUM_QUOTE_URL = "https://api-v3.raydium.io/compute/swap-base-in"
METEORA_QUOTE_URL = "https://app.meteora.ag/amm/quote"


async def _quote_pump_curve(
    mint: str,
    side: str,
    notional_sol: float,
    sol_price_usd: float,
) -> Optional[VenueQuote]:
    from pump_decoder import fetch_curve_state, CurveState

    # Need curve address — try to look up from DB
    curve_address = None
    try:
        from db import get_db
        with get_db() as conn:
            row = conn.execute(
                "SELECT curve_address FROM tokens WHERE mint=?", (mint,)
            ).fetchone()
            if row:
                curve_address = row["curve_address"]
    except Exception:
        pass

    if not curve_address:
        return None

    state = await fetch_curve_state(curve_address)
    if state is None or state.complete:
        return None

    lamports = int(notional_sol * 1e9)

    if side == "BUY":
        tokens_out = state.buy_quote(lamports)
        if tokens_out <= 0:
            return None
        fair = state.virtual_token_reserves * lamports // state.virtual_sol_reserves
        slip = (fair - tokens_out) / fair if fair > 0 else 1.0
        fee_pct = 0.01  # Pump.fun 1% protocol fee
        return VenueQuote(
            venue="PUMP_CURVE",
            expected_out=tokens_out / 1e6,
            fees_usd=notional_sol * sol_price_usd * fee_pct,
            slippage_pct=slip,
            confidence=0.95,
            rpc_url=HELIUS_RPC_URL,
            raw={"tokens_out": tokens_out, "state_progress": state.progress},
        )
    else:  # SELL
        token_amount = int(notional_sol * 1e9)  # here notional is tokens
        sol_out = state.sell_quote(token_amount)
        if sol_out <= 0:
            return None
        fair_sol = state.virtual_sol_reserves * token_amount // state.virtual_token_reserves
        slip = (fair_sol - sol_out) / fair_sol if fair_sol > 0 else 1.0
        return VenueQuote(
            venue="PUMP_CURVE",
            expected_out=sol_out / 1e9,
            fees_usd=(sol_out / 1e9) * sol_price_usd * 0.01,
            slippage_pct=slip,
            confidence=0.95,
            rpc_url=HELIUS_RPC_URL,
            raw={"sol_out": sol_out},
        )


async def _quote_jupiter(
    mint: str,
    side: str,
    notional_lamports: int,
) -> Optional[VenueQuote]:
    """Jupiter aggregator quote (covers Raydium, Meteora, etc.)."""
    WSOL = "So11111111111111111111111111111111111111112"
    if side == "BUY":
        input_mint, output_mint = WSOL, mint
    else:
        input_mint, output_mint = mint, WSOL

    params = {
        "inputMint": input_mint,
        "outputMint": output_mint,
        "amount": str(notional_lamports),
        "slippageBps": str(int(MAX_SLIPPAGE_PCT * 10_000)),
        "onlyDirectRoutes": "false",
    }

    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(JUPITER_QUOTE_URL, params=params)
            data = resp.json()
    except Exception:
        return None

    if "outAmount" not in data:
        return None

    out_amount = int(data["outAmount"])
    price_impact = float(data.get("priceImpactPct", 0))
    route_plan = data.get("routePlan", [])
    venue_label = route_plan[0]["swapInfo"]["label"] if route_plan else "JUPITER"

    return VenueQuote(
        venue=venue_label,
        expected_out=out_amount / 1e9 if side == "SELL" else out_amount / 1e6,
        fees_usd=0.0,   # fees embedded in price impact
        slippage_pct=price_impact / 100,
        confidence=0.85,
        rpc_url=HELIUS_RPC_URL,
        raw=data,
    )


def _score_quote(q: VenueQuote) -> float:
    """Higher is better. Penalise high slippage and historic failure rate."""
    slip_penalty = q.slippage_pct * 2.0
    fail_penalty = _failure_rates.get(q.venue, 0.1) * 0.5
    return q.expected_out * (1 - slip_penalty - fail_penalty) * q.confidence


async def get_best_quote(
    mint: str,
    side: str,              # "BUY" or "SELL"
    notional_sol: float,
    sol_price_usd: float,
) -> Optional[VenueQuote]:
    """Run all venue quotes in parallel and return the best one."""
    lamports = int(notional_sol * 1e9)

    tasks = [
        _quote_pump_curve(mint, side, notional_sol, sol_price_usd),
        _quote_jupiter(mint, side, lamports),
    ]

    results = await asyncio.gather(*tasks, return_exceptions=True)
    quotes = [r for r in results if isinstance(r, VenueQuote) and r.slippage_pct <= MAX_SLIPPAGE_PCT]

    if not quotes:
        return None

    return max(quotes, key=_score_quote)


def record_fill_outcome(venue: str, success: bool):
    """Update rolling failure rate with exponential smoothing."""
    alpha = 0.1
    prev = _failure_rates.get(venue, 0.1)
    outcome = 0.0 if success else 1.0
    _failure_rates[venue] = (1 - alpha) * prev + alpha * outcome

"""
Safety agent: freeze authority, mint authority, creator rug rate, sellability.
"""

import time
from dataclasses import dataclass, field
from typing import Optional

import httpx

from config import HELIUS_RPC_URL
from pump_decoder import fetch_curve_state


@dataclass
class RedTeamResult:
    score: float = 0.0          # higher = safer
    flags: list[str] = field(default_factory=list)
    rug_rate: float = 0.0
    has_freeze: bool = False
    has_mint_auth: bool = False
    sellability_ok: bool = True
    reject_reason: str = ""


async def _fetch_mint_info(mint: str) -> Optional[dict]:
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "getAccountInfo",
        "params": [mint, {"encoding": "jsonParsed", "commitment": "confirmed"}],
    }
    async with httpx.AsyncClient(timeout=4.0) as client:
        resp = await client.post(HELIUS_RPC_URL, json=payload)
        result = resp.json().get("result", {})
        return result.get("value") if result else None


def _check_creator_rug_rate(creator: str) -> float:
    """Return rug rate for a creator from DB. 0.0 if unknown."""
    try:
        from db import get_db
        with get_db() as conn:
            row = conn.execute(
                "SELECT rug_count, success_count FROM creators WHERE address=?",
                (creator,),
            ).fetchone()
            if row:
                total = row["rug_count"] + row["success_count"]
                if total >= 3:
                    return row["rug_count"] / total
    except Exception:
        pass
    return 0.0


async def evaluate(
    mint: str,
    curve_address: str,
    creator: Optional[str] = None,
) -> RedTeamResult:
    result = RedTeamResult()

    # Check mint account for freeze / mint authority
    mint_info = await _fetch_mint_info(mint)
    if mint_info:
        parsed = mint_info.get("data", {})
        if isinstance(parsed, dict):
            info = parsed.get("parsed", {}).get("info", {})
            freeze_auth = info.get("freezeAuthority")
            mint_auth = info.get("mintAuthority")
            if freeze_auth:
                result.has_freeze = True
                result.flags.append(f"freeze_authority:{freeze_auth[:8]}")
            if mint_auth:
                result.has_mint_auth = True
                result.flags.append(f"mint_authority:{mint_auth[:8]}")

    if result.has_freeze:
        result.reject_reason = "freeze authority present"
        result.score = 0.0
        return result

    # Creator rug rate
    if creator:
        rug_rate = _check_creator_rug_rate(creator)
        result.rug_rate = rug_rate
        if rug_rate > 0.6:
            result.flags.append(f"creator_rug_rate:{rug_rate:.0%}")
            result.reject_reason = f"creator rug rate {rug_rate:.0%}"
            result.score = 0.0
            return result

    # Sellability: simulate sell 1 token through curve
    state = await fetch_curve_state(curve_address)
    if state is not None and not state.complete:
        one_token = int(1e6)  # 1 token in smallest units
        sol_out = state.sell_quote(one_token)
        if sol_out <= 0:
            result.sellability_ok = False
            result.flags.append("sell_quote_zero")
    elif state is None:
        result.flags.append("curve_not_found")
        result.sellability_ok = False

    if not result.sellability_ok:
        result.reject_reason = "token not sellable"
        result.score = 0.1
        return result

    # Composite safety score
    rug_penalty = result.rug_rate * 0.4
    mint_auth_penalty = 0.2 if result.has_mint_auth else 0.0
    result.score = max(0.0, 1.0 - rug_penalty - mint_auth_penalty)

    return result

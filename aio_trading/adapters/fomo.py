"""
FOMO per-CA lookup and execution cost probe.

FomoExecutionProbe decodes a real FOMO transaction to measure:
- exact SOL spent gross vs net to curve
- FOMO's actual fee amount and percentage
- route: PUMP_CURVE / PUMP_SWAP / RAYDIUM / UNKNOWN
- true effective cost %

This is critical — we have never measured FOMO's real execution cost.
"""

from dataclasses import dataclass
from typing import Optional

import httpx

from config import HELIUS_RPC_URL, PUMP_PROGRAM_ID


@dataclass
class FomoProbeResult:
    tx_sig: str
    mint: str
    route: str           # PUMP_CURVE / PUMP_SWAP / RAYDIUM / UNKNOWN
    sol_gross: float     # total SOL spent
    sol_to_curve: float  # SOL actually going to the bonding curve
    fomo_fee_sol: float
    fomo_fee_pct: float
    effective_cost_pct: float


async def probe_fomo_tx(tx_sig: str, mint: str) -> Optional[FomoProbeResult]:
    """Decode a real FOMO tx to measure actual execution cost."""
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "getTransaction",
        "params": [
            tx_sig,
            {"encoding": "jsonParsed", "commitment": "confirmed", "maxSupportedTransactionVersion": 0},
        ],
    }
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post(HELIUS_RPC_URL, json=payload)
        tx = resp.json().get("result")

    if not tx:
        return None

    try:
        meta = tx.get("meta", {})
        pre_bals = meta.get("preBalances", [])
        post_bals = meta.get("postBalances", [])
        accounts = tx["transaction"]["message"]["accountKeys"]

        def get_sol_change(addr: str) -> float:
            for i, acc in enumerate(accounts):
                a = acc if isinstance(acc, str) else acc.get("pubkey", "")
                if a == addr:
                    return (post_bals[i] - pre_bals[i]) / 1e9
            return 0.0

        # Find the initiator (first signer)
        initiator = None
        for acc in accounts:
            a = acc if isinstance(acc, str) else acc.get("pubkey", "")
            is_signer = acc.get("signer", False) if isinstance(acc, dict) else False
            if is_signer:
                initiator = a
                break

        sol_gross = abs(get_sol_change(initiator)) if initiator else 0.0

        # Detect route from inner instructions
        inner_ixs = meta.get("innerInstructions", [])
        programs_called = set()
        for inner in inner_ixs:
            for ix in inner.get("instructions", []):
                pid = ix.get("programId", "") if isinstance(ix, dict) else ""
                programs_called.add(pid)

        RAYDIUM_V4 = "675kPX9MHTjS2zt1qfr1NYHuzeLXfQM9H24wFSUt1Mp8"
        if PUMP_PROGRAM_ID in programs_called:
            route = "PUMP_CURVE"
        elif RAYDIUM_V4 in programs_called:
            route = "RAYDIUM"
        else:
            route = "UNKNOWN"

        # Curve SOL change (bonding curve account)
        curve_sol = 0.0
        for acc in accounts:
            a = acc if isinstance(acc, str) else acc.get("pubkey", "")
            ch = get_sol_change(a)
            if ch > 0 and a != initiator:
                curve_sol = max(curve_sol, ch)

        fomo_fee_sol = sol_gross - curve_sol if sol_gross > curve_sol else 0.0
        fomo_fee_pct = fomo_fee_sol / sol_gross if sol_gross > 0 else 0.0
        effective_cost_pct = sol_gross / curve_sol - 1.0 if curve_sol > 0 else 0.0

        return FomoProbeResult(
            tx_sig=tx_sig,
            mint=mint,
            route=route,
            sol_gross=sol_gross,
            sol_to_curve=curve_sol,
            fomo_fee_sol=fomo_fee_sol,
            fomo_fee_pct=fomo_fee_pct,
            effective_cost_pct=effective_cost_pct,
        )

    except Exception as e:
        print(f"[FOMO PROBE] Parse error: {e}")
        return None


# Running average of measured FOMO fees
_fomo_fee_samples: list[float] = []


def record_fomo_fee(fomo_fee_pct: float):
    _fomo_fee_samples.append(fomo_fee_pct)


def average_fomo_fee_pct() -> float:
    if not _fomo_fee_samples:
        return 0.0
    return sum(_fomo_fee_samples) / len(_fomo_fee_samples)

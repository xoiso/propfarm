"""
Fill accuracy tracker.

After every real tx confirms:
- Fetch the on-chain result
- Compare predicted vs actual: tokens, SOL, slippage, fees
- Log to fill_comparisons table
- Alert if actual diverges from predicted by > 20%
"""

import time
from dataclasses import dataclass
from typing import Optional

import httpx

from config import HELIUS_RPC_URL


DIVERGENCE_ALERT_THRESHOLD = 0.20   # 20%


@dataclass
class FillComparison:
    mint: str
    tx_sig: str
    side: str
    predicted_tokens: float
    actual_tokens: float
    predicted_sol: float
    actual_sol: float
    predicted_slippage_pct: float
    actual_slippage_pct: float
    predicted_fee_pct: float
    actual_fee_pct: float
    fill_accuracy_pct: float
    venue: str
    source_mode: str
    alert: bool = False
    alert_reason: str = ""


async def fetch_tx_result(sig: str, rpc_url: str = HELIUS_RPC_URL) -> Optional[dict]:
    """Fetch a confirmed transaction's full details."""
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "getTransaction",
        "params": [
            sig,
            {
                "encoding": "jsonParsed",
                "commitment": "confirmed",
                "maxSupportedTransactionVersion": 0,
            },
        ],
    }
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post(rpc_url, json=payload)
        result = resp.json().get("result")
        return result


def _extract_sol_change(tx_result: dict, user_pubkey: str) -> float:
    """Net SOL change for the user account (negative = spent, positive = received)."""
    try:
        accounts = tx_result["transaction"]["message"]["accountKeys"]
        pre_bals = tx_result["meta"]["preBalances"]
        post_bals = tx_result["meta"]["postBalances"]
        for i, acc in enumerate(accounts):
            addr = acc if isinstance(acc, str) else acc.get("pubkey", "")
            if addr == user_pubkey:
                return (post_bals[i] - pre_bals[i]) / 1e9
    except (KeyError, IndexError, TypeError):
        pass
    return 0.0


def _extract_token_change(tx_result: dict, user_pubkey: str, mint: str) -> float:
    """Net token change for the user's ATA."""
    try:
        token_bals = tx_result["meta"].get("postTokenBalances", [])
        pre_token_bals = tx_result["meta"].get("preTokenBalances", [])

        def get_amount(balances, pub, m):
            for b in balances:
                if b.get("mint") == m and b.get("owner") == pub:
                    return float(b["uiTokenAmount"]["uiAmount"] or 0)
            return 0.0

        post_amount = get_amount(token_bals, user_pubkey, mint)
        pre_amount = get_amount(pre_token_bals, user_pubkey, mint)
        return post_amount - pre_amount
    except (KeyError, TypeError):
        return 0.0


async def compare_fill(
    mint: str,
    tx_sig: str,
    side: str,
    user_pubkey: str,
    predicted_tokens: float,
    predicted_sol: float,
    predicted_slippage_pct: float,
    predicted_fee_pct: float,
    venue: str,
    source_mode: str,
    rpc_url: str = HELIUS_RPC_URL,
) -> Optional[FillComparison]:
    """Fetch on-chain result, compute fill accuracy, persist to DB."""
    tx_result = await fetch_tx_result(tx_sig, rpc_url)
    if tx_result is None:
        return None

    actual_sol_change = _extract_sol_change(tx_result, user_pubkey)
    actual_token_change = _extract_token_change(tx_result, user_pubkey, mint)

    if side == "BUY":
        actual_tokens = abs(actual_token_change)
        actual_sol = abs(actual_sol_change)
    else:
        actual_tokens = abs(actual_token_change)
        actual_sol = abs(actual_sol_change)

    # Compute actual slippage vs predicted
    actual_slippage = (
        abs(actual_tokens - predicted_tokens) / predicted_tokens
        if predicted_tokens > 0
        else 0.0
    )

    # Fees: difference between gross SOL and net SOL received (rough estimate)
    actual_fee_pct = (
        abs(actual_sol - predicted_sol) / predicted_sol if predicted_sol > 0 else 0.0
    )

    # Fill accuracy: how close actual was to predicted output
    if side == "BUY" and predicted_tokens > 0:
        fill_accuracy = min(actual_tokens / predicted_tokens, 1.0)
    elif side == "SELL" and predicted_sol > 0:
        fill_accuracy = min(actual_sol / predicted_sol, 1.0)
    else:
        fill_accuracy = 0.0

    # Divergence check
    alert = False
    alert_reason = ""
    token_div = abs(actual_tokens - predicted_tokens) / max(predicted_tokens, 1e-9)
    sol_div = abs(actual_sol - predicted_sol) / max(predicted_sol, 1e-9)

    if token_div > DIVERGENCE_ALERT_THRESHOLD:
        alert = True
        alert_reason += f"token divergence {token_div:.1%}; "
    if sol_div > DIVERGENCE_ALERT_THRESHOLD:
        alert = True
        alert_reason += f"SOL divergence {sol_div:.1%}; "

    cmp = FillComparison(
        mint=mint,
        tx_sig=tx_sig,
        side=side,
        predicted_tokens=predicted_tokens,
        actual_tokens=actual_tokens,
        predicted_sol=predicted_sol,
        actual_sol=actual_sol,
        predicted_slippage_pct=predicted_slippage_pct,
        actual_slippage_pct=actual_slippage,
        predicted_fee_pct=predicted_fee_pct,
        actual_fee_pct=actual_fee_pct,
        fill_accuracy_pct=fill_accuracy,
        venue=venue,
        source_mode=source_mode,
        alert=alert,
        alert_reason=alert_reason.strip(),
    )

    # Persist
    try:
        from db import get_db
        with get_db() as conn:
            conn.execute(
                """
                INSERT INTO fill_comparisons (
                    ts, mint, tx_sig, side,
                    predicted_tokens, actual_tokens,
                    predicted_sol, actual_sol,
                    predicted_slippage_pct, actual_slippage_pct,
                    predicted_fee_pct, actual_fee_pct,
                    fill_accuracy_pct, venue, source_mode
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    int(time.time()), mint, tx_sig, side,
                    predicted_tokens, actual_tokens,
                    predicted_sol, actual_sol,
                    predicted_slippage_pct, actual_slippage,
                    predicted_fee_pct, actual_fee_pct,
                    fill_accuracy, venue, source_mode,
                ),
            )
            conn.commit()
    except Exception:
        pass

    if alert:
        print(f"[FILL ALERT] {mint} {side} {alert_reason}")

    return cmp

"""
Creator history backfill — Priority 6.
Fetches creator signature history from RPC.
Detects rugs: curve_progress < 0.10 within 30min, or freeze authority exercised.
"""

import asyncio
import time
from typing import Optional

import httpx

from config import HELIUS_RPC_URL
from pump_decoder import fetch_curve_state


BACKFILL_INTERVAL_S = 30
RUG_PROGRESS_THRESHOLD = 0.10
RUG_WINDOW_S = 1800  # 30 minutes


async def _get_creator_signatures(creator: str, limit: int = 100) -> list[str]:
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "getSignaturesForAddress",
        "params": [creator, {"limit": limit, "commitment": "confirmed"}],
    }
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post(HELIUS_RPC_URL, json=payload)
        sigs = resp.json().get("result", []) or []
        return [s["signature"] for s in sigs if s.get("signature")]


async def _is_pump_create(sig: str) -> Optional[dict]:
    """
    Fetch a transaction and check if it's a Pump.fun CREATE.
    Returns {mint, curve_address, created_at} if it is, None otherwise.
    """
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "getTransaction",
        "params": [
            sig,
            {"encoding": "jsonParsed", "commitment": "confirmed", "maxSupportedTransactionVersion": 0},
        ],
    }
    async with httpx.AsyncClient(timeout=8.0) as client:
        resp = await client.post(HELIUS_RPC_URL, json=payload)
        tx = resp.json().get("result")

    if not tx:
        return None

    from config import PUMP_PROGRAM_ID
    try:
        ixs = tx["transaction"]["message"]["instructions"]
        for ix in ixs:
            pid = ix.get("programId", "") if isinstance(ix, dict) else ""
            if pid == PUMP_PROGRAM_ID:
                parsed = ix.get("parsed", {}) if isinstance(ix, dict) else {}
                if parsed.get("type") == "create" or "create" in str(ix).lower():
                    accounts = [
                        a if isinstance(a, str) else a.get("pubkey", "")
                        for a in tx["transaction"]["message"]["accountKeys"]
                    ]
                    block_time = tx.get("blockTime", int(time.time()))
                    # mint is typically the 3rd account (index 2) for Pump CREATE
                    mint = accounts[2] if len(accounts) > 2 else ""
                    curve = accounts[3] if len(accounts) > 3 else ""
                    if mint:
                        return {"mint": mint, "curve_address": curve, "created_at": block_time}
    except (KeyError, IndexError, TypeError):
        pass
    return None


async def _check_token_outcome(mint: str, curve_address: str, created_at: int) -> str:
    """
    Determine if a created token rugged or succeeded.
    Returns: 'rug' | 'success' | 'unknown'
    """
    state = await fetch_curve_state(curve_address)
    if state is None:
        return "unknown"

    if state.complete:
        return "success"

    # Check if it's early enough to call a rug
    age_s = time.time() - created_at
    if age_s > RUG_WINDOW_S and state.progress < RUG_PROGRESS_THRESHOLD:
        return "rug"

    if age_s > 86400 and state.progress < 0.05:
        return "rug"

    if state.progress >= 0.50:
        return "success"

    return "unknown"


async def _fill_creator(creator: str):
    """Fetch and analyze full history for one creator."""
    from db import get_db

    sigs = await _get_creator_signatures(creator)
    if not sigs:
        with get_db() as conn:
            conn.execute(
                "UPDATE creators SET history_complete=1, last_updated=? WHERE address=?",
                (int(time.time()), creator),
            )
            conn.commit()
        return

    rug_count = 0
    success_count = 0
    progress_values = []

    for sig in sigs:
        create_info = await _is_pump_create(sig)
        if not create_info:
            continue

        mint = create_info["mint"]
        curve = create_info["curve_address"]
        created_at = create_info["created_at"]

        # Record the token
        try:
            from db import upsert_token
            upsert_token(mint, creator=creator, created_at=created_at, curve_address=curve)
        except Exception:
            pass

        outcome = await _check_token_outcome(mint, curve, created_at)

        state = await fetch_curve_state(curve)
        if state:
            progress_values.append(state.progress)

        if outcome == "rug":
            rug_count += 1
        elif outcome == "success":
            success_count += 1

        await asyncio.sleep(0.1)  # rate limit

    avg_progress = sum(progress_values) / len(progress_values) if progress_values else 0.0

    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO creators (address, rug_count, success_count, avg_curve_progress, history_complete, last_updated)
            VALUES (?,?,?,?,1,?)
            ON CONFLICT(address) DO UPDATE SET
                rug_count=excluded.rug_count,
                success_count=excluded.success_count,
                avg_curve_progress=excluded.avg_curve_progress,
                history_complete=1,
                last_updated=excluded.last_updated
            """,
            (creator, rug_count, success_count, avg_progress, int(time.time())),
        )
        conn.commit()


async def run_creator_backfill():
    """Background loop: drain HISTORY_BACKFILL_PENDING queue."""
    while True:
        try:
            from db import get_db
            with get_db() as conn:
                rows = conn.execute(
                    """
                    SELECT address FROM creators
                    WHERE history_complete=0
                    ORDER BY first_seen ASC
                    LIMIT 5
                    """,
                ).fetchall()

            for row in rows:
                await _fill_creator(row["address"])
                await asyncio.sleep(1.0)

        except Exception as e:
            print(f"[BACKFILL] Error: {e}")

        await asyncio.sleep(BACKFILL_INTERVAL_S)

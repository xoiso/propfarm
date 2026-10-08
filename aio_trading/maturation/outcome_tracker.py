"""
Outcome maturation loop (Priority 7).
Every 10 minutes: find wallet_trades that matured (>2h ago, not yet scored).
Fetch price at maturity, compute outcome_return/MFE/MAE, trigger wallet rescoring.
"""

import asyncio
import time

from config import WALLET_MATURITY_WINDOW_S
from wallet_scorer import compute_wallet_score


MATURATION_INTERVAL_S = 600  # 10 minutes


async def _get_price_at_time(mint: str, target_ts: int) -> float:
    """
    Fetch approximate token price at a historical timestamp.
    Primary: use DB curve state snapshots.
    Fallback: Jupiter price history (if available).
    """
    try:
        from db import get_db
        with get_db() as conn:
            # Look for a recent position that held this mint at that time
            row = conn.execute(
                """
                SELECT entry_price_usd FROM positions
                WHERE mint=? AND opened_at <= ? AND (closed_at >= ? OR closed_at IS NULL)
                ORDER BY ABS(opened_at - ?) LIMIT 1
                """,
                (mint, target_ts, target_ts, target_ts),
            ).fetchone()
            if row and row["entry_price_usd"]:
                return float(row["entry_price_usd"])
    except Exception:
        pass

    # Jupiter historical price (free tier, limited)
    try:
        import httpx
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(
                "https://price.jup.ag/v4/price",
                params={"ids": mint, "vsToken": "USDC"},
            )
            data = resp.json()
            price = data.get("data", {}).get(mint, {}).get("price", 0.0)
            return float(price)
    except Exception:
        return 0.0


async def _compute_mfe_mae(mint: str, entry_ts: int, entry_price: float) -> tuple[float, float]:
    """Estimate MFE and MAE in first 2h after entry from DB positions."""
    try:
        from db import get_db
        with get_db() as conn:
            rows = conn.execute(
                """
                SELECT peak_price_usd, trough_price_usd, entry_price_usd
                FROM positions WHERE mint=? AND opened_at BETWEEN ? AND ?
                """,
                (mint, entry_ts - 60, entry_ts + WALLET_MATURITY_WINDOW_S),
            ).fetchall()
        if rows:
            peaks = [r["peak_price_usd"] for r in rows if r["peak_price_usd"]]
            troughs = [r["trough_price_usd"] for r in rows if r["trough_price_usd"]]
            if peaks and entry_price > 0:
                mfe = (max(peaks) - entry_price) / entry_price
            else:
                mfe = 0.0
            if troughs and entry_price > 0:
                mae = (min(troughs) - entry_price) / entry_price
            else:
                mae = 0.0
            return mfe, mae
    except Exception:
        pass
    return 0.0, 0.0


async def mature_pending_trades():
    """Find and mature all wallet_trades older than 2h."""
    from db import get_db
    now = int(time.time())
    cutoff = now - WALLET_MATURITY_WINDOW_S

    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT id, wallet, mint, price_usd, block_time
            FROM wallet_trades
            WHERE matured=0 AND block_time < ?
            LIMIT 200
            """,
            (cutoff,),
        ).fetchall()

    if not rows:
        return

    wallets_to_rescore = set()

    for row in rows:
        trade_id = row["id"]
        mint = row["mint"]
        entry_price = row["price_usd"] or 0.0
        entry_ts = row["block_time"] or 0

        target_ts = entry_ts + WALLET_MATURITY_WINDOW_S
        price_at_maturity = await _get_price_at_time(mint, target_ts)

        if entry_price > 0 and price_at_maturity > 0:
            outcome_return = (price_at_maturity - entry_price) / entry_price
        else:
            outcome_return = 0.0

        mfe, mae = await _compute_mfe_mae(mint, entry_ts, entry_price)

        try:
            from db import get_db
            with get_db() as conn:
                conn.execute(
                    """
                    UPDATE wallet_trades SET
                        matured=1, matured_at=?, outcome_return=?, mfe=?, mae=?
                    WHERE id=?
                    """,
                    (now, outcome_return, mfe, mae, trade_id),
                )
                conn.commit()
        except Exception:
            continue

        wallets_to_rescore.add(row["wallet"])

    # Trigger wallet rescoring
    for wallet in wallets_to_rescore:
        compute_wallet_score(wallet, use_cache=False)


async def run_outcome_tracker():
    """Background loop — matures trades every 10 minutes."""
    while True:
        try:
            await mature_pending_trades()
        except Exception as e:
            print(f"[MATURATION] Error: {e}")
        await asyncio.sleep(MATURATION_INTERVAL_S)

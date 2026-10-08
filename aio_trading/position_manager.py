"""
Position manager. Runs every 5 seconds.
Checks all OPEN/PARTIAL positions and decides: HOLD / HOLD_TRAIL / PARTIAL / REDUCE / EXIT.
Executes real sells when SHADOW_MODE=false.
"""

import asyncio
import time

from config import (
    HARD_STOP_PCT,
    PARTIAL_SELL_FRACTION,
    PARTIAL_TARGET_HC_PCT,
    PARTIAL_TARGET_SNIPER_PCT,
    POSITION_CHECK_INTERVAL_S,
    RUNNER_HOLD_MFE_PCT,
    SHADOW_MODE,
    TRAIL_STOP_FROM_PEAK_PCT,
    TRAIL_TRIGGER_PCT,
)
from pump_decoder import fetch_curve_state


async def _get_current_price(mint: str, curve_address: str) -> float:
    """Fetch current token price from curve state."""
    try:
        state = await fetch_curve_state(curve_address)
        if state is None or state.complete:
            return 0.0
        # Price per token in USD (rough: sol_reserve / token_reserve * sol_price)
        from agents.market import _get_sol_price
        sol_price = await _get_sol_price()
        if state.virtual_token_reserves <= 0:
            return 0.0
        return (state.virtual_sol_reserves / 1e9 * sol_price) / (state.virtual_token_reserves / 1e6)
    except Exception:
        return 0.0


def _decide_action(position: dict, current_price: float) -> str:
    """Pure function: current price → action string."""
    entry = position["entry_price_usd"] or 0.0
    if entry <= 0:
        return "HOLD"

    peak = position["peak_price_usd"] or entry
    mfe = (peak - entry) / entry if entry > 0 else 0.0
    current_return = (current_price - entry) / entry if entry > 0 else 0.0
    peak_drawdown = (current_price - peak) / peak if peak > 0 else 0.0

    # Hard stop
    if current_return <= HARD_STOP_PCT:
        return "EXIT"

    # Trail stop: triggered after MFE >= 20%
    if mfe >= TRAIL_TRIGGER_PCT and peak_drawdown <= -TRAIL_STOP_FROM_PEAK_PCT:
        return "EXIT"

    # Runner hold: at +150% MFE, don't exit early
    if mfe >= RUNNER_HOLD_MFE_PCT:
        return "HOLD_TRAIL"

    # Partial sell targets
    mode = position["strategy_mode"] or "SNIPER"
    partial_target = (
        PARTIAL_TARGET_SNIPER_PCT if mode == "SNIPER" else PARTIAL_TARGET_HC_PCT
    )
    if current_return >= partial_target and position["status"] == "OPEN":
        return "PARTIAL"

    return "HOLD"


async def _apply_action(position: dict, action: str, current_price: float):
    """Apply the decided action to a position. Executes real sell when live."""
    from db import get_db

    pos_id = position["id"]
    mint = position["mint"]
    peak = max(position["peak_price_usd"] or 0.0, current_price)

    with get_db() as conn:
        conn.execute(
            "UPDATE positions SET peak_price_usd=? WHERE id=?",
            (peak, pos_id),
        )
        conn.commit()

    if action == "HOLD" or action == "HOLD_TRAIL":
        return

    if action in ("EXIT", "PARTIAL"):
        fraction = 1.0 if action == "EXIT" else PARTIAL_SELL_FRACTION
        tokens_held = position["actual_tokens"] or position["tokens_held"] or 0.0
        tokens_to_sell = int(tokens_held * fraction * 1e6)  # smallest units

        if SHADOW_MODE or not tokens_to_sell:
            # Shadow update only
            with get_db() as conn:
                if action == "EXIT":
                    outcome = (current_price - (position["entry_price_usd"] or 0)) / max(position["entry_price_usd"] or 1, 1e-9)
                    conn.execute(
                        "UPDATE positions SET status='CLOSED', closed_at=?, exit_price_usd=?, outcome_return=? WHERE id=?",
                        (int(time.time()), current_price, outcome, pos_id),
                    )
                else:
                    conn.execute(
                        "UPDATE positions SET status='PARTIAL' WHERE id=?",
                        (pos_id,),
                    )
                conn.commit()
            return

        # Live sell
        try:
            from executor.signer import get_signer
            from executor.venue_router import get_best_quote
            from executor.trade import (
                build_pump_sell_instruction,
                send_transaction,
                confirm_transaction,
            )
            from executor.fill_tracker import compare_fill

            signer = get_signer()
            user_pubkey = signer.get_public_key()

            from agents.market import _get_sol_price
            sol_price = await _get_sol_price()
            notional_sol_est = tokens_to_sell / 1e6 * current_price / sol_price

            quote = await get_best_quote(
                mint=mint,
                side="SELL",
                notional_sol=notional_sol_est,
                sol_price_usd=sol_price,
            )

            curve_address = ""
            try:
                with get_db() as conn:
                    row = conn.execute("SELECT curve_address FROM tokens WHERE mint=?", (mint,)).fetchone()
                    if row:
                        curve_address = row["curve_address"] or ""
            except Exception:
                pass

            min_sol_lamports = int(notional_sol_est * 1e9 * 0.90)  # 10% slippage floor
            ix = build_pump_sell_instruction(
                mint=mint,
                curve_address=curve_address,
                token_amount=tokens_to_sell,
                min_sol_out=min_sol_lamports,
                user_pubkey=user_pubkey,
            )

            from config import HELIUS_RPC_URL
            from solders.transaction import Transaction  # type: ignore
            from solders.message import Message  # type: ignore
            from solders.pubkey import Pubkey  # type: ignore
            msg = Message([ix], Pubkey.from_string(user_pubkey))
            tx = Transaction.__new__(Transaction)

            sig = await send_transaction(tx, signer, HELIUS_RPC_URL)
            confirmed = await confirm_transaction(sig, timeout_ms=8_000)

            if confirmed:
                with get_db() as conn:
                    if action == "EXIT":
                        outcome = (current_price - (position["entry_price_usd"] or 0)) / max(position["entry_price_usd"] or 1, 1e-9)
                        conn.execute(
                            "UPDATE positions SET status='CLOSED', closed_at=?, exit_price_usd=?, exit_tx_sig=?, outcome_return=? WHERE id=?",
                            (int(time.time()), current_price, sig, outcome, pos_id),
                        )
                    else:
                        conn.execute(
                            "UPDATE positions SET status='PARTIAL', exit_tx_sig=? WHERE id=?",
                            (sig, pos_id),
                        )
                    conn.commit()

                await compare_fill(
                    mint=mint, tx_sig=sig, side="SELL",
                    user_pubkey=user_pubkey,
                    predicted_tokens=tokens_to_sell / 1e6,
                    predicted_sol=notional_sol_est,
                    predicted_slippage_pct=quote.slippage_pct if quote else 0.05,
                    predicted_fee_pct=0.01,
                    venue=quote.venue if quote else "UNKNOWN",
                    source_mode=position["strategy_mode"] or "UNKNOWN",
                )
            else:
                print(f"[POS_MGR] Sell failed for {mint}")

        except Exception as e:
            print(f"[POS_MGR] Sell error for {mint}: {e}")


async def run_position_manager():
    """Main loop: check all open positions every 5 seconds."""
    while True:
        try:
            from db import get_db
            with get_db() as conn:
                rows = conn.execute(
                    "SELECT * FROM positions WHERE status IN ('OPEN','PARTIAL')"
                ).fetchall()

            for row in rows:
                pos = dict(row)
                mint = pos["mint"]

                curve_address = ""
                try:
                    from db import get_db
                    with get_db() as conn:
                        t = conn.execute("SELECT curve_address FROM tokens WHERE mint=?", (mint,)).fetchone()
                        if t:
                            curve_address = t["curve_address"] or ""
                except Exception:
                    pass

                current_price = await _get_current_price(mint, curve_address)
                if current_price <= 0:
                    continue

                action = _decide_action(pos, current_price)
                await _apply_action(pos, action, current_price)

        except Exception as e:
            print(f"[POS_MGR] Loop error: {e}")

        await asyncio.sleep(POSITION_CHECK_INTERVAL_S)

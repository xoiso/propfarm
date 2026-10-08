"""
Final decision maker. Runs all agents with timeouts.
Executes real buys when SHADOW_MODE=false AND edge_proven().
"""

import asyncio
import time
from dataclasses import dataclass, field
from typing import Optional

from config import (
    FORENSICS_TIMEOUT_MS,
    HC_MIN_FORENSICS,
    HC_MIN_INDEPENDENT_SOURCES,
    JITO_ENABLED,
    JITO_MIN_SIZE_FOR_BUNDLE_USD,
    MARKET_TIMEOUT_MS,
    PIPELINE_HARD_CAP_MS,
    PROFIT_CHASER_MIN_MC,
    REDTEAM_TIMEOUT_MS,
    SHADOW_MODE,
    SNIPER_CURVE_MAX,
)


@dataclass
class RawCandidate:
    mint: str
    curve_address: str
    creator: Optional[str]
    discovery_source: str
    buying_wallets: list[str] = field(default_factory=list)
    all_sources: list[str] = field(default_factory=list)
    trigger_wallet: Optional[str] = None
    first_seen_ts: int = field(default_factory=lambda: int(time.time()))


async def _with_timeout(coro, timeout_ms: int):
    try:
        return await asyncio.wait_for(coro, timeout=timeout_ms / 1000)
    except asyncio.TimeoutError:
        return None


def _classify_mode(
    curve_progress: float,
    forensics_score: float,
    independent_sources: int,
    market_cap_usd: float,
) -> str:
    if curve_progress < SNIPER_CURVE_MAX:
        return "SNIPER"
    if forensics_score >= HC_MIN_FORENSICS and independent_sources >= HC_MIN_INDEPENDENT_SOURCES:
        return "HIGH_CONVICTION"
    if market_cap_usd >= PROFIT_CHASER_MIN_MC:
        return "PROFIT_CHASER"
    return "SNIPER"


async def process_candidate(candidate: RawCandidate) -> Optional[dict]:
    start = time.monotonic()

    from agents.forensics import evaluate as forensics_eval
    from agents.market import evaluate as market_eval
    from agents.redteam import evaluate as redteam_eval
    from agents.portfolio import evaluate as portfolio_eval

    # Run forensics + market in parallel; redteam waits for market (needs curve_address)
    forensics_task = _with_timeout(
        forensics_eval(
            mint=candidate.mint,
            raw_sources=candidate.all_sources,
            buying_wallets=candidate.buying_wallets,
            trigger_wallet=candidate.trigger_wallet,
        ),
        FORENSICS_TIMEOUT_MS,
    )
    market_task = _with_timeout(
        market_eval(
            mint=candidate.mint,
            curve_address=candidate.curve_address,
            position_size_usd=18.0,  # initial estimate; refined after sizing
        ),
        MARKET_TIMEOUT_MS,
    )

    forensics_result, market_result = await asyncio.gather(forensics_task, market_task)

    if forensics_result is None or market_result is None:
        return _record_rejection(candidate, "agent timeout", start)

    # Early exit on hard redteam blocks — run after cheap gates
    if (market_result.reject_reason or forensics_result.reject_reason):
        reason = market_result.reject_reason or forensics_result.reject_reason
        return _record_rejection(candidate, reason, start)

    redteam_result = await _with_timeout(
        redteam_eval(
            mint=candidate.mint,
            curve_address=candidate.curve_address,
            creator=candidate.creator,
        ),
        REDTEAM_TIMEOUT_MS,
    )

    if redteam_result is None or redteam_result.reject_reason:
        reason = redteam_result.reject_reason if redteam_result else "redteam timeout"
        return _record_rejection(candidate, reason, start)

    # Classify strategy mode
    mode = _classify_mode(
        market_result.curve_progress,
        forensics_result.score,
        forensics_result.independent_sources,
        market_result.market_cap_usd,
    )

    # Combined score
    combined = (
        forensics_result.score * 0.40
        + market_result.score * 0.30
        + redteam_result.score * 0.30
    )

    portfolio_result = portfolio_eval(
        combined_score=combined,
        corroboration_score=forensics_result.corroboration_score,
        strategy_mode=mode,
        capacity_usd=market_result.capacity_usd,
        reject_reason="",
    )

    if portfolio_result.reject_reason:
        return _record_rejection(candidate, portfolio_result.reject_reason, start)

    # Pipeline hard cap check
    elapsed_ms = (time.monotonic() - start) * 1000
    if elapsed_ms > PIPELINE_HARD_CAP_MS:
        return _record_rejection(candidate, f"pipeline cap exceeded {elapsed_ms:.0f}ms", start)

    # Open position
    candidate_id = _save_candidate(
        candidate, combined, forensics_result, market_result,
        redteam_result, mode, "APPROVED",
    )

    position_id = await _open_position(
        candidate=candidate,
        candidate_id=candidate_id,
        mode=mode,
        size_usd=portfolio_result.recommended_size_usd,
        sizing_tier=portfolio_result.sizing_tier,
        market_result=market_result,
        forensics_result=forensics_result,
    )

    return {
        "mint": candidate.mint,
        "decision": "APPROVED",
        "mode": mode,
        "size_usd": portfolio_result.recommended_size_usd,
        "tier": portfolio_result.sizing_tier,
        "combined_score": combined,
        "position_id": position_id,
    }


def _record_rejection(candidate: RawCandidate, reason: str, start: float) -> dict:
    _save_candidate(candidate, 0.0, None, None, None, "UNKNOWN", "REJECTED", reason)
    return {"mint": candidate.mint, "decision": "REJECTED", "reason": reason}


def _save_candidate(
    candidate: RawCandidate,
    combined: float,
    forensics_result,
    market_result,
    redteam_result,
    mode: str,
    decision: str,
    reject_reason: str = "",
) -> Optional[int]:
    try:
        from db import get_db
        with get_db() as conn:
            cur = conn.execute(
                """
                INSERT INTO candidates (
                    mint, discovery_ts, discovery_source,
                    combined_score, forensics_score, market_score, redteam_score,
                    corroboration_score, independent_sources,
                    strategy_mode, decision, reject_reason,
                    curve_progress, market_cap_usd
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    candidate.mint,
                    candidate.first_seen_ts,
                    candidate.discovery_source,
                    combined,
                    forensics_result.score if forensics_result else 0.0,
                    market_result.score if market_result else 0.0,
                    redteam_result.score if redteam_result else 0.0,
                    forensics_result.corroboration_score if forensics_result else 0.0,
                    forensics_result.independent_sources if forensics_result else 0,
                    mode,
                    decision,
                    reject_reason,
                    market_result.curve_progress if market_result else 0.0,
                    market_result.market_cap_usd if market_result else 0.0,
                ),
            )
            conn.commit()
            return cur.lastrowid
    except Exception:
        return None


async def _open_position(
    candidate: RawCandidate,
    candidate_id: Optional[int],
    mode: str,
    size_usd: float,
    sizing_tier: str,
    market_result,
    forensics_result,
) -> Optional[int]:
    """Write shadow position or execute real buy when live."""
    import time as _time
    from db import get_db

    # Estimate entry price
    entry_price = market_result.market_cap_usd / 1_000_000_000 if market_result.market_cap_usd else 0.0

    with get_db() as conn:
        cur = conn.execute(
            """
            INSERT INTO positions (
                mint, opened_at, status, strategy_mode,
                recommended_size_usd, actual_size_usd,
                sizing_tier, entry_price_usd,
                shadow, candidate_id
            ) VALUES (?,?,?,?,?,?,?,?,?,?)
            """,
            (
                candidate.mint,
                int(_time.time()),
                "OPEN",
                mode,
                size_usd,
                size_usd,   # shadow: actual = recommended
                sizing_tier,
                entry_price,
                1,          # shadow by default
                candidate_id,
            ),
        )
        conn.commit()
        position_id = cur.lastrowid

    if SHADOW_MODE:
        return position_id

    # Live execution path
    from validator.forward_validator import edge_proven
    if not edge_proven():
        print(f"[ORCH] SHADOW override: edge not proven yet for {candidate.mint}")
        return position_id

    try:
        from executor.signer import get_signer
        from executor.venue_router import get_best_quote
        from executor.trade import (
            build_pump_buy_instruction,
            send_transaction,
            confirm_transaction,
        )
        from executor.jito import submit_bundle, confirm_bundle
        from executor.fill_tracker import compare_fill

        signer = get_signer()
        user_pubkey = signer.get_public_key()
        sol_amount = size_usd / market_result.sol_price

        quote = await get_best_quote(
            mint=candidate.mint,
            side="BUY",
            notional_sol=sol_amount,
            sol_price_usd=market_result.sol_price,
        )

        if quote is None:
            print(f"[ORCH] No venue quote for {candidate.mint}, staying shadow")
            return position_id

        expected_tokens = int(quote.expected_out * 1e6)
        ix = build_pump_buy_instruction(
            mint=candidate.mint,
            curve_address=candidate.curve_address,
            sol_amount=sol_amount,
            slippage_bps=int(market_result.slippage_at_position * 10_000 * 1.5),
            user_pubkey=user_pubkey,
            expected_tokens=expected_tokens,
        )

        from solders.transaction import Transaction  # type: ignore
        from solders.message import Message  # type: ignore
        from solders.pubkey import Pubkey  # type: ignore
        msg = Message([ix], Pubkey.from_string(user_pubkey))
        tx = Transaction.__new__(Transaction)

        use_jito = JITO_ENABLED and size_usd >= JITO_MIN_SIZE_FOR_BUNDLE_USD

        if use_jito:
            bundle_id = await submit_bundle(
                transactions=[tx],
                tip_lamports=100_000,
                user_pubkey=user_pubkey,
                rpc_url=market_result.sol_price,  # rpc_url from config
                signer=signer,
            )
            confirmed = await confirm_bundle(bundle_id)
            sig = bundle_id
        else:
            from config import HELIUS_RPC_URL
            sig = await send_transaction(tx, signer, HELIUS_RPC_URL)
            confirmed = await confirm_transaction(sig, timeout_ms=8_000)

        if confirmed:
            with get_db() as conn:
                conn.execute(
                    "UPDATE positions SET shadow=0, entry_tx_sig=? WHERE id=?",
                    (sig, position_id),
                )
                conn.commit()
            await compare_fill(
                mint=candidate.mint,
                tx_sig=sig,
                side="BUY",
                user_pubkey=user_pubkey,
                predicted_tokens=quote.expected_out,
                predicted_sol=sol_amount,
                predicted_slippage_pct=quote.slippage_pct,
                predicted_fee_pct=0.01,
                venue=quote.venue,
                source_mode=mode,
            )
        else:
            with get_db() as conn:
                conn.execute(
                    "UPDATE positions SET status='FAILED' WHERE id=?",
                    (position_id,),
                )
                conn.commit()
            print(f"[ORCH] Buy failed for {candidate.mint}")

    except Exception as e:
        print(f"[ORCH] Execution error for {candidate.mint}: {e}")

    return position_id

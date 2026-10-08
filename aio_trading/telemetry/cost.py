"""
Cost telemetry (Priority 5).
Tracks Helius credits consumed per pipeline stage.
Alerts when on pace to exceed daily budget.
"""

import asyncio
import time
from collections import defaultdict

from config import MAX_DAILY_CREDITS

# Credits per RPC call estimate (Helius pricing, verify on Helius dashboard)
CREDITS_PER_CALL = {
    "getAccountInfo": 1,
    "getTransaction": 5,
    "getSignatureStatuses": 1,
    "sendTransaction": 5,
    "getLatestBlockhash": 1,
    "logsSubscribe": 10,  # per connection
    "getTokenAccountsByOwner": 2,
    "default": 1,
}

_session_start = time.time()
_stage_totals: dict[str, dict[str, float]] = defaultdict(lambda: {"calls": 0, "credits": 0, "elapsed_ms": 0})


def record_call(
    stage: str,
    method: str,
    mint: str = "",
    elapsed_ms: float = 0.0,
    count: int = 1,
):
    """Record an RPC call against a pipeline stage."""
    credits = CREDITS_PER_CALL.get(method, CREDITS_PER_CALL["default"]) * count
    _stage_totals[stage]["calls"] += count
    _stage_totals[stage]["credits"] += credits
    _stage_totals[stage]["elapsed_ms"] += elapsed_ms

    try:
        from db import get_db
        with get_db() as conn:
            conn.execute(
                """
                INSERT INTO cost_telemetry (ts, stage, mint, rpc_calls, credits_est, elapsed_ms)
                VALUES (?,?,?,?,?,?)
                """,
                (int(time.time()), stage, mint, count, credits, elapsed_ms),
            )
            conn.commit()
    except Exception:
        pass


def credits_today() -> float:
    """Sum all credits recorded since session start."""
    return sum(v["credits"] for v in _stage_totals.values())


def hourly_rate() -> float:
    elapsed_h = (time.time() - _session_start) / 3600
    if elapsed_h < 0.1:
        return 0.0
    return credits_today() / elapsed_h


def projected_daily() -> float:
    return hourly_rate() * 24


def is_over_budget() -> bool:
    return projected_daily() > MAX_DAILY_CREDITS


def print_cost_report():
    total = credits_today()
    proj = projected_daily()
    rate = hourly_rate()
    pct = proj / MAX_DAILY_CREDITS * 100

    print(f"[COST] Credits today: {total:.0f} | Rate: {rate:.0f}/hr | Projected: {proj:.0f}/day ({pct:.0f}% of {MAX_DAILY_CREDITS})")
    if is_over_budget():
        print(f"  *** OVER BUDGET ALERT: projected {proj:.0f} > limit {MAX_DAILY_CREDITS}")

    print("  By stage:")
    for stage, stats in sorted(_stage_totals.items(), key=lambda x: -x[1]["credits"]):
        print(f"    {stage}: {stats['calls']:.0f} calls, {stats['credits']:.0f} credits, {stats['elapsed_ms']:.0f}ms")


async def run_cost_monitor():
    """Background loop — prints cost report every 5 minutes and alerts on overrun."""
    while True:
        await asyncio.sleep(300)
        print_cost_report()
        if is_over_budget():
            print("[COST] ALERT: Helius credit budget pace exceeded. Consider rate-limiting sources.")

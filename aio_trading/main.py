"""
AIO Memecoin Trading System — Autonomous Continuous Operation.
SHADOW_MODE=true until edge_proven() == True.
"""

import asyncio
import signal
import time
from collections import defaultdict

from config import (
    CANDIDATE_QUEUE_MAXSIZE,
    HEALTH_CHECK_INTERVAL_S,
    MAX_PIPELINE_WORKERS,
    SHADOW_MODE,
    STATS_INTERVAL_S,
)
from db import init_db

_shutdown_event = asyncio.Event()
_stats: dict = defaultdict(int)


# ── Startup sequence ──────────────────────────────────────────────────────────

async def startup():
    print("[MAIN] Initializing database...")
    init_db()

    print("[MAIN] Running engineering readiness check...")
    from validator.forward_validator import check_engineering
    eng = check_engineering()
    if not eng.db_initialized:
        raise RuntimeError("DB failed to initialize")
    print(f"[MAIN] Engineering: DB={eng.db_initialized} RPC={eng.rpc_reachable}")

    print("[MAIN] Syncing provider permissions to DB...")
    from provider.permissions import sync_permissions_to_db
    sync_permissions_to_db()

    if SHADOW_MODE:
        print("[MAIN] SHADOW_MODE=true — positions are paper only, no real transactions.")
    else:
        from validator.forward_validator import edge_proven
        if not edge_proven():
            print("[MAIN] WARNING: SHADOW_MODE=false but edge not proven. Will stay shadow per forward_validator.")


# ── Component crash recovery ──────────────────────────────────────────────────

async def _run_with_recovery(name: str, coro_fn, *args, **kwargs):
    """Restart a component on crash with exponential backoff."""
    backoff = 1
    while not _shutdown_event.is_set():
        try:
            await coro_fn(*args, **kwargs)
        except asyncio.CancelledError:
            break
        except Exception as e:
            if _shutdown_event.is_set():
                break
            print(f"[{name}] CRASHED: {e} — retrying in {backoff}s")
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 30)
        else:
            break  # clean exit


# ── Pipeline worker ───────────────────────────────────────────────────────────

async def _pipeline_worker(queue: asyncio.Queue, semaphore: asyncio.Semaphore):
    from agents.orchestrator import process_candidate
    while not _shutdown_event.is_set():
        try:
            candidate = await asyncio.wait_for(queue.get(), timeout=1.0)
        except asyncio.TimeoutError:
            continue
        async with semaphore:
            try:
                result = await process_candidate(candidate)
                if result:
                    _stats["processed"] += 1
                    if result.get("decision") == "APPROVED":
                        _stats["approved"] += 1
                    else:
                        _stats["rejected"] += 1
            except Exception as e:
                print(f"[PIPELINE] Worker error: {e}")
            finally:
                queue.task_done()


# ── Health check ──────────────────────────────────────────────────────────────

async def _health_monitor(queue: asyncio.Queue):
    while not _shutdown_event.is_set():
        await asyncio.sleep(HEALTH_CHECK_INTERVAL_S)
        issues = []

        # DB accessible
        try:
            from db import get_db
            with get_db() as conn:
                conn.execute("SELECT 1").fetchone()
        except Exception as e:
            issues.append(f"DB unreachable: {e}")

        # Queue size
        qsize = queue.qsize()
        if qsize > CANDIDATE_QUEUE_MAXSIZE * 0.80:
            issues.append(f"Queue {qsize}/{CANDIDATE_QUEUE_MAXSIZE} ({qsize/CANDIDATE_QUEUE_MAXSIZE:.0%} full)")

        # Positions without recent price updates (> 5 min)
        try:
            from db import get_db
            cutoff = int(time.time()) - 300
            with get_db() as conn:
                stale = conn.execute(
                    "SELECT COUNT(*) as n FROM positions WHERE status='OPEN' AND opened_at < ?",
                    (cutoff,),
                ).fetchone()["n"]
            if stale > 0:
                issues.append(f"{stale} open positions older than 5min (position_manager may be stalled)")
        except Exception:
            pass

        if issues:
            for issue in issues:
                print(f"[HEALTH] WARN: {issue}")


# ── Stats printer ─────────────────────────────────────────────────────────────

async def _stats_printer():
    while not _shutdown_event.is_set():
        await asyncio.sleep(STATS_INTERVAL_S)
        proc = _stats["processed"]
        appr = _stats["approved"]
        rej = _stats["rejected"]
        print(
            f"[STATS] processed={proc} approved={appr} rejected={rej} "
            f"shadow={'ON' if SHADOW_MODE else 'OFF'}"
        )
        try:
            from telemetry.cost import print_cost_report
            print_cost_report()
        except Exception:
            pass


# ── Graceful shutdown ─────────────────────────────────────────────────────────

def _handle_signal(*args):
    print("\n[MAIN] Shutdown signal received — stopping gracefully...")
    _shutdown_event.set()


# ── Main ──────────────────────────────────────────────────────────────────────

async def run():
    await startup()

    queue: asyncio.Queue = asyncio.Queue(maxsize=CANDIDATE_QUEUE_MAXSIZE)
    semaphore = asyncio.Semaphore(MAX_PIPELINE_WORKERS)

    tasks = [
        # Scout sources
        asyncio.create_task(
            _run_with_recovery("SCOUT", _scout_runner, queue)
        ),
        # Pipeline workers
        *[
            asyncio.create_task(_pipeline_worker(queue, semaphore))
            for _ in range(MAX_PIPELINE_WORKERS)
        ],
        # Position manager
        asyncio.create_task(
            _run_with_recovery("POS_MGR", _pos_manager_runner)
        ),
        # Creator backfill
        asyncio.create_task(
            _run_with_recovery("BACKFILL", _backfill_runner)
        ),
        # Outcome tracker
        asyncio.create_task(
            _run_with_recovery("MATURATION", _maturation_runner)
        ),
        # Stats
        asyncio.create_task(_stats_printer()),
        # Health
        asyncio.create_task(_health_monitor(queue)),
        # Cost telemetry
        asyncio.create_task(
            _run_with_recovery("COST", _cost_runner)
        ),
        # Edge discovery (daily)
        asyncio.create_task(
            _run_with_recovery("EDGE_DISC", _edge_discovery_runner)
        ),
    ]

    await _shutdown_event.wait()

    print("[MAIN] Cancelling tasks...")
    for t in tasks:
        t.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    print("[MAIN] Shutdown complete.")


async def _scout_runner(queue):
    from agents.scout import run_scout
    await run_scout(queue)


async def _pos_manager_runner():
    from position_manager import run_position_manager
    await run_position_manager()


async def _backfill_runner():
    from creator_backfill import run_creator_backfill
    await run_creator_backfill()


async def _maturation_runner():
    from maturation.outcome_tracker import run_outcome_tracker
    await run_outcome_tracker()


async def _cost_runner():
    from telemetry.cost import run_cost_monitor
    await run_cost_monitor()


async def _edge_discovery_runner():
    from analytics.edge_discovery import run_edge_discovery
    while True:
        try:
            run_edge_discovery()
        except Exception as e:
            print(f"[EDGE_DISC] Error: {e}")
        await asyncio.sleep(86400)  # once per day


if __name__ == "__main__":
    import sys
    loop = asyncio.get_event_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, _handle_signal)
    try:
        loop.run_until_complete(run())
    finally:
        loop.close()

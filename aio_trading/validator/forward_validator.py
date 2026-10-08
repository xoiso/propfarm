"""
Forward validator (Priority 9).
Two separate dashboards: ENGINEERING_READINESS and EDGE_EVIDENCE.
Only when edge_proven() == True does the orchestrator allow SHADOW_MODE=false.
"""

import time
from dataclasses import dataclass, field
from typing import Optional

from config import DB_PATH, HELIUS_RPC_URL, SHADOW_MODE

MIN_TRADES_FOR_EDGE = 50
MIN_POSITIVE_EXPECTANCY = 0.0


@dataclass
class EngineeringChecks:
    db_initialized: bool = False
    rpc_reachable: bool = False
    pump_decoder_ok: bool = False
    wallet_scorer_ok: bool = False
    shadow_positions_recording: bool = False
    fill_tracker_operational: bool = False
    errors: list[str] = field(default_factory=list)


@dataclass
class EdgeChecks:
    n_matured_trades: int = 0
    win_rate: float = 0.0
    avg_return: float = 0.0
    expectancy: float = 0.0
    expectancy_ex_top_5: float = 0.0
    runner_frequency: float = 0.0
    by_mode: dict = field(default_factory=dict)
    by_source: dict = field(default_factory=dict)
    collection_days: float = 0.0
    proven: bool = False
    reason: str = ""


def check_engineering() -> EngineeringChecks:
    checks = EngineeringChecks()

    # DB accessible
    try:
        from db import get_db, init_db
        init_db()
        with get_db() as conn:
            conn.execute("SELECT 1").fetchone()
        checks.db_initialized = True
    except Exception as e:
        checks.errors.append(f"DB: {e}")

    # RPC reachable
    try:
        import httpx
        resp = httpx.post(
            HELIUS_RPC_URL,
            json={"jsonrpc": "2.0", "id": 1, "method": "getHealth"},
            timeout=5.0,
        )
        if resp.json().get("result") == "ok":
            checks.rpc_reachable = True
        else:
            checks.errors.append("RPC: not healthy")
    except Exception as e:
        checks.errors.append(f"RPC: {e}")

    # Pump decoder
    try:
        from pump_decoder import CurveState
        state = CurveState(
            virtual_token_reserves=1_073_000_000_000_000,
            virtual_sol_reserves=30_000_000_000,
            real_token_reserves=793_100_000_000_000,
            real_sol_reserves=0,
            token_total_supply=1_000_000_000_000_000,
            complete=False,
        )
        out = state.buy_quote(1_000_000_000)
        assert out > 0
        checks.pump_decoder_ok = True
    except Exception as e:
        checks.errors.append(f"pump_decoder: {e}")

    # Wallet scorer
    try:
        from wallet_scorer import compute_wallet_score
        profile = compute_wallet_score("TEST_ADDRESS_DOES_NOT_EXIST", as_of=int(time.time()))
        assert profile is not None
        checks.wallet_scorer_ok = True
    except Exception as e:
        checks.errors.append(f"wallet_scorer: {e}")

    # Shadow positions recording
    try:
        from db import get_db
        with get_db() as conn:
            count = conn.execute("SELECT COUNT(*) as n FROM positions WHERE shadow=1").fetchone()["n"]
        checks.shadow_positions_recording = True  # table accessible
    except Exception as e:
        checks.errors.append(f"shadow_positions: {e}")

    # Fill tracker (only relevant when not shadow)
    if not SHADOW_MODE:
        try:
            from db import get_db
            with get_db() as conn:
                conn.execute("SELECT COUNT(*) FROM fill_comparisons").fetchone()
            checks.fill_tracker_operational = True
        except Exception as e:
            checks.errors.append(f"fill_tracker: {e}")
    else:
        checks.fill_tracker_operational = True  # N/A in shadow mode

    return checks


def check_edge() -> EdgeChecks:
    checks = EdgeChecks()

    try:
        from db import get_db
        with get_db() as conn:
            rows = conn.execute(
                """
                SELECT p.outcome_return, p.opened_at, p.strategy_mode,
                       c.discovery_source
                FROM positions p
                LEFT JOIN candidates c ON p.candidate_id = c.id
                WHERE p.status = 'CLOSED' AND p.outcome_return IS NOT NULL
                ORDER BY p.opened_at ASC
                """,
            ).fetchall()

        if not rows:
            checks.reason = "no closed positions yet"
            return checks

        returns = [r["outcome_return"] for r in rows]
        checks.n_matured_trades = len(returns)
        checks.win_rate = sum(1 for r in returns if r > 0) / len(returns)
        checks.avg_return = sum(returns) / len(returns)
        checks.expectancy = checks.avg_return

        # Expectancy excluding top 5 winners
        if len(returns) > 5:
            sorted_returns = sorted(returns)
            ex_top5 = sorted_returns[:-5]
            checks.expectancy_ex_top_5 = sum(ex_top5) / len(ex_top5)

        # Runner frequency
        checks.runner_frequency = sum(1 for r in returns if r >= 1.0) / len(returns)

        # Collection days
        if rows:
            first_ts = rows[0]["opened_at"] or int(time.time())
            checks.collection_days = (time.time() - first_ts) / 86400

        # By mode
        from collections import defaultdict
        mode_returns: dict = defaultdict(list)
        source_returns: dict = defaultdict(list)
        for r in rows:
            mode_returns[r["strategy_mode"] or "UNKNOWN"].append(r["outcome_return"])
            source_returns[r["discovery_source"] or "UNKNOWN"].append(r["outcome_return"])

        checks.by_mode = {
            m: {"n": len(v), "avg": sum(v)/len(v), "win_rate": sum(1 for x in v if x > 0)/len(v)}
            for m, v in mode_returns.items()
        }
        checks.by_source = {
            s: {"n": len(v), "avg": sum(v)/len(v), "win_rate": sum(1 for x in v if x > 0)/len(v)}
            for s, v in source_returns.items()
        }

        # Edge proven criteria
        if checks.n_matured_trades < MIN_TRADES_FOR_EDGE:
            checks.reason = f"need {MIN_TRADES_FOR_EDGE} trades, have {checks.n_matured_trades}"
        elif checks.expectancy <= MIN_POSITIVE_EXPECTANCY:
            checks.reason = f"expectancy {checks.expectancy:.3f} <= 0"
        elif checks.expectancy_ex_top_5 <= 0 and checks.n_matured_trades > 5:
            checks.reason = f"expectancy ex-top-5 is {checks.expectancy_ex_top_5:.3f} <= 0 (runners driving result)"
        else:
            checks.proven = True
            checks.reason = f"{checks.n_matured_trades} trades, expectancy={checks.expectancy:.3f}"

    except Exception as e:
        checks.reason = f"error: {e}"

    return checks


def engineering_ready() -> bool:
    eng = check_engineering()
    return (
        eng.db_initialized
        and eng.rpc_reachable
        and eng.pump_decoder_ok
        and eng.wallet_scorer_ok
        and eng.shadow_positions_recording
        and eng.fill_tracker_operational
    )


def edge_proven() -> bool:
    return check_edge().proven


def print_report():
    print("=" * 60)
    print("ENGINEERING READINESS")
    print("=" * 60)
    eng = check_engineering()
    print(f"  DB initialized:          {'✓' if eng.db_initialized else '✗'}")
    print(f"  RPC reachable:           {'✓' if eng.rpc_reachable else '✗'}")
    print(f"  Pump decoder OK:         {'✓' if eng.pump_decoder_ok else '✗'}")
    print(f"  Wallet scorer OK:        {'✓' if eng.wallet_scorer_ok else '✗'}")
    print(f"  Shadow positions:        {'✓' if eng.shadow_positions_recording else '✗'}")
    print(f"  Fill tracker:            {'✓' if eng.fill_tracker_operational else '✗'}")
    if eng.errors:
        for err in eng.errors:
            print(f"  ERROR: {err}")
    ready = engineering_ready()
    print(f"  READY: {'YES' if ready else 'NO'}")

    print()
    print("=" * 60)
    print("EDGE EVIDENCE")
    print("=" * 60)
    edge = check_edge()
    print(f"  Matured trades:          {edge.n_matured_trades} (need {MIN_TRADES_FOR_EDGE})")
    print(f"  Win rate:                {edge.win_rate:.1%}")
    print(f"  Avg return:              {edge.avg_return:.3f}")
    print(f"  Expectancy:              {edge.expectancy:.3f}")
    print(f"  Expectancy ex-top-5:     {edge.expectancy_ex_top_5:.3f}")
    print(f"  Runner frequency:        {edge.runner_frequency:.1%}")
    print(f"  Collection days:         {edge.collection_days:.1f}")
    if edge.by_mode:
        print("  By mode:")
        for m, s in edge.by_mode.items():
            print(f"    {m}: n={s['n']} avg={s['avg']:.3f} wr={s['win_rate']:.0%}")
    if edge.by_source:
        print("  By source:")
        for src, s in sorted(edge.by_source.items(), key=lambda x: -x[1]["avg"])[:5]:
            print(f"    {src}: n={s['n']} avg={s['avg']:.3f} wr={s['win_rate']:.0%}")
    print(f"  EDGE PROVEN: {'YES ✓' if edge.proven else 'NO — ' + edge.reason}")
    print()
    print(f"  LIVE TRADING ALLOWED: {'YES (disable SHADOW_MODE)' if edge.proven and ready else 'NO'}")

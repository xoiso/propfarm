"""
Discovery agent. 8 live sources → unified asyncio.Queue of RawCandidate objects.
First-seen tracking per mint per source for lead-lag measurement.
"""

import asyncio
import time
from collections import defaultdict
from typing import Optional

from config import (
    CANDIDATE_QUEUE_MAXSIZE,
    HELIUS_WS_URL,
    POLL_BIRDEYE_S,
    POLL_DEXSCREENER_S,
    POLL_FOMO_S,
    POLL_GECKOTERM_S,
    POLL_GMGN_NEW_S,
    POLL_GMGN_TREND_S,
    POLL_PADRE_S,
)
from agents.orchestrator import RawCandidate


# Per-source first-seen registry {source: {mint: ts}}
_first_seen: dict[str, dict[str, int]] = defaultdict(dict)
# Global first-seen across all sources
_global_first_seen: dict[str, int] = {}


def _record_seen(source: str, mint: str) -> tuple[bool, int]:
    """
    Record when a source first saw a mint.
    Returns (is_new_globally, first_seen_ts).
    """
    now = int(time.time())
    if mint not in _first_seen[source]:
        _first_seen[source][mint] = now

    is_new = mint not in _global_first_seen
    if is_new:
        _global_first_seen[mint] = now
    return is_new, _global_first_seen[mint]


async def _pump_ws_source(queue: asyncio.Queue):
    """Helius WebSocket — chain-native Pump.fun creates (fastest source)."""
    import json
    import websockets  # type: ignore

    PUMP_PROGRAM = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBymwbrt"

    while True:
        try:
            async with websockets.connect(HELIUS_WS_URL, ping_interval=20) as ws:
                sub = {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "logsSubscribe",
                    "params": [
                        {"mentions": [PUMP_PROGRAM]},
                        {"commitment": "confirmed"},
                    ],
                }
                await ws.send(json.dumps(sub))
                async for raw in ws:
                    msg = json.loads(raw)
                    params = msg.get("params", {})
                    result = params.get("result", {})
                    value = result.get("value", {}) if result else {}
                    logs = value.get("logs", [])
                    sig = value.get("signature", "")

                    # Look for a Create log
                    if not any("Create" in log for log in logs):
                        continue

                    # Extract mint from logs (simplified; real impl parses tx)
                    mint = _extract_mint_from_logs(logs, sig)
                    if not mint:
                        continue

                    is_new, first_ts = _record_seen("PUMP_WS", mint)
                    if not is_new:
                        continue

                    candidate = RawCandidate(
                        mint=mint,
                        curve_address="",   # resolve from tx
                        creator=None,
                        discovery_source="PUMP_WS",
                        all_sources=["PUMP_WS"],
                        first_seen_ts=first_ts,
                    )
                    if not queue.full():
                        await queue.put(candidate)

        except Exception as e:
            print(f"[SCOUT/PUMP_WS] Error: {e}, reconnecting...")
            await asyncio.sleep(2)


def _extract_mint_from_logs(logs: list[str], sig: str) -> Optional[str]:
    """Best-effort mint extraction from pump log lines."""
    for log in logs:
        if "Program log: Instruction: Create" in log:
            # Real implementation would fetch + parse the tx
            # Placeholder: return sig as token identifier for scaffold
            return None
    return None


async def _poll_source(
    source_name: str,
    fetch_fn,
    interval_s: float,
    queue: asyncio.Queue,
):
    """Generic polling wrapper for HTTP-based sources."""
    while True:
        try:
            tokens = await fetch_fn()
            for token in tokens:
                mint = token.get("mint") or token.get("address", "")
                if not mint:
                    continue
                is_new, first_ts = _record_seen(source_name, mint)
                candidate = RawCandidate(
                    mint=mint,
                    curve_address=token.get("curve_address", ""),
                    creator=token.get("creator"),
                    discovery_source=source_name,
                    all_sources=[source_name],
                    buying_wallets=token.get("buying_wallets", []),
                    first_seen_ts=first_ts,
                )
                # Merge sources if already queued (best effort)
                if not queue.full():
                    await queue.put(candidate)
        except Exception as e:
            print(f"[SCOUT/{source_name}] Poll error: {e}")
        await asyncio.sleep(interval_s)


async def run_scout(queue: asyncio.Queue):
    """Start all discovery sources concurrently."""
    from adapters.gmgn import fetch_trending as gmgn_trend, fetch_new as gmgn_new
    from adapters.dexscreener import fetch_new as dex_new
    from adapters.birdeye import fetch_trending as bird_trend
    from adapters.geckoterm import fetch_new as gecko_new
    from adapters.padre import fetch_calls as padre_calls

    tasks = [
        asyncio.create_task(_pump_ws_source(queue)),
        asyncio.create_task(_poll_source("GMGN_TREND", gmgn_trend, POLL_GMGN_TREND_S, queue)),
        asyncio.create_task(_poll_source("GMGN_NEW", gmgn_new, POLL_GMGN_NEW_S, queue)),
        asyncio.create_task(_poll_source("DEXSCREENER_NEW", dex_new, POLL_DEXSCREENER_S, queue)),
        asyncio.create_task(_poll_source("BIRDEYE_TREND", bird_trend, POLL_BIRDEYE_S, queue)),
        asyncio.create_task(_poll_source("GECKOTERM_NEW", gecko_new, POLL_GECKOTERM_S, queue)),
        asyncio.create_task(_poll_source("PADRE", padre_calls, POLL_PADRE_S, queue)),
    ]
    await asyncio.gather(*tasks)


def get_first_seen_data() -> dict[str, dict[str, int]]:
    """Return snapshot of per-source first-seen timestamps for analysis."""
    return {src: dict(mints) for src, mints in _first_seen.items()}

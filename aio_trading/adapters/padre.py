"""Padre/Terminal token calls, normalized parser."""

import httpx

# Padre/Trenches public API (verify endpoint before use)
BASE = "https://api.padre.lol/v1"


async def fetch_calls() -> list[dict]:
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(f"{BASE}/calls", params={"chain": "solana", "limit": 30})
            data = resp.json()
            calls = data.get("calls", []) or data.get("data", []) or []
            result = []
            for call in calls:
                mint = (
                    call.get("contract_address")
                    or call.get("mint")
                    or call.get("token", {}).get("address", "")
                )
                if not mint:
                    continue
                caller = call.get("caller") or call.get("wallet", "")
                result.append({
                    "mint": mint,
                    "curve_address": "",
                    "creator": None,
                    "buying_wallets": [caller] if caller else [],
                })
            return result
    except Exception:
        return []

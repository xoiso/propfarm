"""GeckoTerminal new + trending pools."""

import httpx

BASE = "https://api.geckoterminal.com/api/v2"


async def fetch_new() -> list[dict]:
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(
                f"{BASE}/networks/solana/new_pools",
                params={"page": 1},
                headers={"Accept": "application/json;version=20230302"},
            )
            data = resp.json()
            pools = data.get("data", []) or []
            return [
                {
                    "mint": p.get("relationships", {}).get("base_token", {}).get("data", {}).get("id", "").replace("solana_", ""),
                    "curve_address": "",
                    "creator": None,
                    "buying_wallets": [],
                }
                for p in pools
            ]
    except Exception:
        return []


async def fetch_trending() -> list[dict]:
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(
                f"{BASE}/networks/solana/trending_pools",
                headers={"Accept": "application/json;version=20230302"},
            )
            data = resp.json()
            pools = data.get("data", []) or []
            return [
                {
                    "mint": p.get("relationships", {}).get("base_token", {}).get("data", {}).get("id", "").replace("solana_", ""),
                    "curve_address": "",
                    "creator": None,
                    "buying_wallets": [],
                }
                for p in pools
            ]
    except Exception:
        return []

"""GMGN trending + new pairs + smart wallets."""

import httpx

BASE = "https://gmgn.ai/defi/quotation/v1"


async def fetch_trending() -> list[dict]:
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(f"{BASE}/pairs/sol/trending", params={"limit": 30})
            data = resp.json()
            tokens = data.get("data", {}).get("pairs", []) or []
            return [
                {
                    "mint": t.get("base_address", ""),
                    "curve_address": "",
                    "creator": None,
                    "buying_wallets": [],
                }
                for t in tokens
                if t.get("base_address")
            ]
    except Exception:
        return []


async def fetch_new() -> list[dict]:
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(f"{BASE}/pairs/sol/new_pairs", params={"limit": 30})
            data = resp.json()
            tokens = data.get("data", {}).get("pairs", []) or []
            return [
                {
                    "mint": t.get("base_address", ""),
                    "curve_address": "",
                    "creator": None,
                    "buying_wallets": [],
                }
                for t in tokens
                if t.get("base_address")
            ]
    except Exception:
        return []


async def fetch_smart_wallets(mint: str) -> list[str]:
    """Return addresses of smart wallets holding this mint."""
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(
                f"{BASE}/token/{mint}/top_holders",
                params={"orderby": "profit", "direction": "desc", "limit": 20},
            )
            data = resp.json()
            holders = data.get("data", {}).get("holders", []) or []
            return [h.get("address", "") for h in holders if h.get("address")]
    except Exception:
        return []

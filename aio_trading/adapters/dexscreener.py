"""DexScreener new + trending Solana pairs."""

import httpx

BASE = "https://api.dexscreener.com/latest/dex"


async def fetch_new() -> list[dict]:
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(f"{BASE}/tokens/sol", params={"sort": "createdAt", "limit": 30})
            data = resp.json()
            pairs = data.get("pairs", []) or []
            return [
                {
                    "mint": p.get("baseToken", {}).get("address", ""),
                    "curve_address": "",
                    "creator": None,
                    "buying_wallets": [],
                }
                for p in pairs
                if p.get("baseToken", {}).get("address")
            ]
    except Exception:
        return []


async def fetch_trending() -> list[dict]:
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(f"{BASE}/tokens/sol", params={"sort": "volumeH1", "limit": 30})
            data = resp.json()
            pairs = data.get("pairs", []) or []
            return [
                {
                    "mint": p.get("baseToken", {}).get("address", ""),
                    "curve_address": "",
                    "creator": None,
                    "buying_wallets": [],
                }
                for p in pairs
                if p.get("baseToken", {}).get("address")
            ]
    except Exception:
        return []


async def lookup_mint(mint: str) -> dict:
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(f"{BASE}/tokens/{mint}")
            data = resp.json()
            pairs = data.get("pairs", [])
            if pairs:
                return pairs[0]
    except Exception:
        pass
    return {}

"""Birdeye trending + new tokens + top traders per mint."""

import os

import httpx

BASE = "https://public-api.birdeye.so"
API_KEY = os.getenv("BIRDEYE_API_KEY", "")


def _headers() -> dict:
    return {"X-API-KEY": API_KEY, "x-chain": "solana"} if API_KEY else {"x-chain": "solana"}


async def fetch_trending() -> list[dict]:
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(
                f"{BASE}/defi/trending_tokens",
                headers=_headers(),
                params={"sort_by": "v24hUSD", "sort_type": "desc", "offset": 0, "limit": 30},
            )
            data = resp.json()
            tokens = data.get("data", {}).get("items", []) or []
            return [
                {"mint": t.get("address", ""), "curve_address": "", "creator": None, "buying_wallets": []}
                for t in tokens if t.get("address")
            ]
    except Exception:
        return []


async def fetch_new() -> list[dict]:
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(
                f"{BASE}/defi/v2/tokens/new_listing",
                headers=_headers(),
                params={"limit": 30},
            )
            data = resp.json()
            tokens = data.get("data", {}).get("items", []) or []
            return [
                {"mint": t.get("address", ""), "curve_address": "", "creator": None, "buying_wallets": []}
                for t in tokens if t.get("address")
            ]
    except Exception:
        return []


async def fetch_top_traders(mint: str) -> list[str]:
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(
                f"{BASE}/defi/v2/tokens/{mint}/top_traders",
                headers=_headers(),
                params={"sort_by": "realized_profit", "sort_type": "desc", "limit": 20},
            )
            data = resp.json()
            traders = data.get("data", {}).get("items", []) or []
            return [t.get("address", "") for t in traders if t.get("address")]
    except Exception:
        return []

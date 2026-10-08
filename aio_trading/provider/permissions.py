"""
Provider permission system (Priority 8).
Tracks what each data/execution provider allows.
UNCERTAIN access is refused and generates an owner-facing permission request.
"""

import time
from dataclasses import dataclass, field
from typing import Optional

from db import get_db


@dataclass
class ProviderPermission:
    provider_name: str
    permission_source: str          # "public_api", "terms_of_service", "assumed", "confirmed"
    date_granted: str               # ISO date or "unknown"
    allowed_access: list[str] = field(default_factory=list)
    forbidden_access: list[str] = field(default_factory=list)
    rate_limit_per_min: int = 60
    automation_allowed: bool = False   # None = UNCERTAIN
    trading_allowed: bool = False
    storage_allowed: bool = False
    notes: str = ""

    def allows(self, access_type: str) -> Optional[bool]:
        """True=allowed, False=forbidden, None=uncertain."""
        if access_type in self.allowed_access:
            return True
        if access_type in self.forbidden_access:
            return False
        return None


# Known permissions state
PERMISSIONS: dict[str, ProviderPermission] = {
    "HELIUS": ProviderPermission(
        provider_name="HELIUS",
        permission_source="api_key_terms",
        date_granted="2024-01-01",
        allowed_access=["read", "websocket", "getAccountInfo", "getTransaction", "sendTransaction", "logsSubscribe"],
        forbidden_access=[],
        rate_limit_per_min=1000,
        automation_allowed=True,
        trading_allowed=False,  # we build our own txs, Helius just relays
        storage_allowed=True,
        notes="API key required. We send our own transactions through Helius RPC.",
    ),
    "PUMP_FUN_PROGRAM": ProviderPermission(
        provider_name="PUMP_FUN_PROGRAM",
        permission_source="public_chain",
        date_granted="genesis",
        allowed_access=["read", "buy", "sell", "create"],
        forbidden_access=[],
        automation_allowed=True,
        trading_allowed=True,
        storage_allowed=False,
        notes="Public on-chain program. Full access.",
    ),
    "GMGN": ProviderPermission(
        provider_name="GMGN",
        permission_source="assumed",
        date_granted="unknown",
        allowed_access=["read"],
        forbidden_access=[],
        rate_limit_per_min=20,
        automation_allowed=None,   # type: ignore  # UNCERTAIN
        trading_allowed=False,
        notes="Public API. Automation status uncertain — verify ToS before scaling.",
    ),
    "PADRE": ProviderPermission(
        provider_name="PADRE",
        permission_source="assumed",
        date_granted="unknown",
        allowed_access=["read"],
        forbidden_access=[],
        rate_limit_per_min=20,
        automation_allowed=None,   # type: ignore
        trading_allowed=False,
        notes="Public API. Automation status uncertain.",
    ),
    "DEXSCREENER": ProviderPermission(
        provider_name="DEXSCREENER",
        permission_source="public_api",
        date_granted="2024-01-01",
        allowed_access=["read"],
        forbidden_access=[],
        rate_limit_per_min=30,
        automation_allowed=True,
        trading_allowed=False,
        notes="Free public API. Rate limit 300/5min.",
    ),
    "BIRDEYE": ProviderPermission(
        provider_name="BIRDEYE",
        permission_source="api_key_terms",
        date_granted="unknown",
        allowed_access=["read"],
        forbidden_access=[],
        rate_limit_per_min=15,
        automation_allowed=True,
        trading_allowed=False,
        notes="Free tier requires API key. 150 req/min on free.",
    ),
    "GECKOTERM": ProviderPermission(
        provider_name="GECKOTERM",
        permission_source="public_api",
        date_granted="2024-01-01",
        allowed_access=["read"],
        forbidden_access=[],
        rate_limit_per_min=30,
        automation_allowed=True,
        trading_allowed=False,
        notes="Free public API.",
    ),
    "FOMO": ProviderPermission(
        provider_name="FOMO",
        permission_source="assumed",
        date_granted="unknown",
        allowed_access=[],
        forbidden_access=[],
        automation_allowed=None,   # type: ignore
        trading_allowed=None,      # type: ignore
        notes="UNCERTAIN. Requires ToS review before automated use.",
    ),
    "JUPITER": ProviderPermission(
        provider_name="JUPITER",
        permission_source="public_api",
        date_granted="2024-01-01",
        allowed_access=["read", "quote", "swap"],
        forbidden_access=[],
        rate_limit_per_min=60,
        automation_allowed=True,
        trading_allowed=True,
        notes="Public API + swap protocol. No key needed for quotes.",
    ),
    "JITO": ProviderPermission(
        provider_name="JITO",
        permission_source="public_api",
        date_granted="2024-01-01",
        allowed_access=["bundle", "read"],
        forbidden_access=[],
        automation_allowed=True,
        trading_allowed=True,
        notes="Public bundle endpoint. Tips required.",
    ),
    "RAYDIUM": ProviderPermission(
        provider_name="RAYDIUM",
        permission_source="public_api",
        date_granted="2024-01-01",
        allowed_access=["read", "swap"],
        forbidden_access=[],
        automation_allowed=True,
        trading_allowed=True,
        notes="Public API + on-chain protocol.",
    ),
}


def require_permission(provider: str, access_type: str) -> bool:
    """
    Returns True if access is allowed.
    Returns False (with a logged warning) if uncertain or forbidden.
    """
    perm = PERMISSIONS.get(provider.upper())
    if perm is None:
        print(f"[PERM] WARNING: Unknown provider '{provider}' — refusing access")
        return False

    allowed = perm.allows(access_type)
    if allowed is True:
        return True
    if allowed is False:
        print(f"[PERM] FORBIDDEN: {provider}.{access_type}")
        return False

    # Uncertain
    request = generate_permission_request(provider)
    print(f"[PERM] UNCERTAIN: {provider}.{access_type}\n{request}")
    _log_uncertain(provider, access_type)
    return False


def generate_permission_request(provider: str) -> str:
    perm = PERMISSIONS.get(provider.upper())
    if perm is None:
        return f"Unknown provider {provider}. Research their ToS before use."
    return (
        f"Permission request for {provider}:\n"
        f"  Current status: {perm.permission_source}\n"
        f"  Notes: {perm.notes}\n"
        f"  Action needed: Review {provider}'s Terms of Service for automated API use.\n"
        f"  Specifically ask: Is automated/programmatic access to their API allowed?\n"
        f"  Document the answer and update PERMISSIONS['{provider.upper()}'] accordingly."
    )


def _log_uncertain(provider: str, access_type: str):
    try:
        from db import log_event
        log_event("PERMISSION_UNCERTAIN", data={"provider": provider, "access_type": access_type})
    except Exception:
        pass


def sync_permissions_to_db():
    """Persist current permission snapshot to DB."""
    import json
    with get_db() as conn:
        for name, perm in PERMISSIONS.items():
            auto = perm.automation_allowed
            trade = perm.trading_allowed
            conn.execute(
                """
                INSERT INTO provider_permissions
                (provider, allowed_json, forbidden_json, automation_allowed,
                 trading_allowed, last_verified, notes)
                VALUES (?,?,?,?,?,?,?)
                ON CONFLICT(provider) DO UPDATE SET
                    allowed_json=excluded.allowed_json,
                    automation_allowed=excluded.automation_allowed,
                    trading_allowed=excluded.trading_allowed,
                    last_verified=excluded.last_verified,
                    notes=excluded.notes
                """,
                (
                    name,
                    json.dumps(perm.allowed_access),
                    json.dumps(perm.forbidden_access),
                    1 if auto else 0,
                    1 if trade else 0,
                    int(time.time()),
                    perm.notes,
                ),
            )
        conn.commit()

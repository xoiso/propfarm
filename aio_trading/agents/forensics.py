"""
Source quality agent: wallet quality, echo detection, lead/lag, corroboration.
"""

import time
from dataclasses import dataclass, field
from typing import Optional

from wallet_scorer import WalletProfile, compute_wallet_score


@dataclass
class ForensicsResult:
    score: float = 0.0
    corroboration_score: float = 0.0
    source_lineage: list[str] = field(default_factory=list)
    independent_sources: int = 0
    wallet_profile: Optional[WalletProfile] = None
    reject_reason: str = ""


# Wallets we consider owned/echo — never used for corroboration
_OWNED_WALLETS: set[str] = set()


def _is_echo(wallet: str, trigger_wallet: Optional[str]) -> bool:
    """
    True if wallet consistently follows trigger_wallet.
    Uses source_scores table to check lead/lag relationship.
    """
    if trigger_wallet is None:
        return False
    if wallet in _OWNED_WALLETS:
        return True
    try:
        from db import get_db
        with get_db() as conn:
            row = conn.execute(
                """
                SELECT conclusion FROM source_scores
                WHERE (source_a=? AND source_b=?)
                   OR (source_a=? AND source_b=?)
                ORDER BY ts DESC LIMIT 1
                """,
                (wallet, trigger_wallet, trigger_wallet, wallet),
            ).fetchone()
            if row and row["conclusion"] in ("B_LEADS", "CONCURRENT"):
                return True
    except Exception:
        pass
    return False


async def evaluate(
    mint: str,
    raw_sources: list[str],
    buying_wallets: list[str],
    trigger_wallet: Optional[str] = None,
    as_of: Optional[int] = None,
) -> ForensicsResult:
    """
    Score a candidate's forensic quality.

    Parameters
    ----------
    raw_sources    : all discovery sources that found this mint
    buying_wallets : wallets that were observed buying
    trigger_wallet : the primary wallet that triggered discovery (for echo check)
    as_of          : point-in-time cutoff for wallet scoring
    """
    if as_of is None:
        as_of = int(time.time())

    result = ForensicsResult(source_lineage=list(raw_sources))

    # Deduplicate and filter echo wallets
    independent_wallets = [
        w for w in set(buying_wallets)
        if w not in _OWNED_WALLETS and not _is_echo(w, trigger_wallet)
    ]

    # Count independent sources (different API endpoints = different intel)
    source_set = set(raw_sources)
    result.independent_sources = len(source_set)

    # Score independent buying wallets
    wallet_scores = []
    best_profile = None
    for wallet in independent_wallets[:10]:  # cap at 10 to stay within latency budget
        profile = compute_wallet_score(wallet, as_of=as_of)
        wallet_scores.append(profile.score)
        if best_profile is None or profile.score > best_profile.score:
            best_profile = profile

    result.wallet_profile = best_profile

    # Corroboration: how many independent high-quality wallets agree?
    qualified = [s for s in wallet_scores if s >= 0.6]
    if len(independent_wallets) > 0:
        result.corroboration_score = min(1.0, len(qualified) / max(1, len(independent_wallets)))
    else:
        result.corroboration_score = 0.0

    # Base forensics score
    source_bonus = min(0.3, result.independent_sources * 0.05)
    wallet_bonus = (sum(wallet_scores) / max(1, len(wallet_scores))) * 0.5 if wallet_scores else 0.0
    corroboration_bonus = result.corroboration_score * 0.3

    result.score = min(1.0, source_bonus + wallet_bonus + corroboration_bonus)

    if result.independent_sources == 0:
        result.reject_reason = "no independent sources"
    elif not wallet_scores:
        result.reject_reason = "no scored wallets"

    return result

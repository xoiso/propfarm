"""Anti-lookahead wallet scoring. Only matured outcomes count."""

import math
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Optional

from config import (
    WALLET_CACHE_SIZE,
    WALLET_CACHE_TTL_S,
    WALLET_MIN_MATURED_TRADES,
    WALLET_MATURITY_WINDOW_S,
)


@dataclass
class WalletProfile:
    address: str
    matured_trade_count: int = 0
    win_rate: float = 0.0
    avg_return: float = 0.0
    avg_mfe: float = 0.0
    recency_weighted_return: float = 0.0
    score: float = 0.0
    as_of: int = 0


class _LRUCache:
    def __init__(self, maxsize: int, ttl: float):
        self._cache: OrderedDict[str, tuple[float, WalletProfile]] = OrderedDict()
        self._maxsize = maxsize
        self._ttl = ttl

    def get(self, key: str) -> Optional[WalletProfile]:
        if key not in self._cache:
            return None
        ts, profile = self._cache[key]
        if time.time() - ts > self._ttl:
            del self._cache[key]
            return None
        self._cache.move_to_end(key)
        return profile

    def set(self, key: str, profile: WalletProfile):
        if key in self._cache:
            self._cache.move_to_end(key)
        self._cache[key] = (time.time(), profile)
        while len(self._cache) > self._maxsize:
            self._cache.popitem(last=False)


_cache = _LRUCache(WALLET_CACHE_SIZE, WALLET_CACHE_TTL_S)


def compute_wallet_score(
    address: str,
    as_of: Optional[int] = None,
    use_cache: bool = True,
) -> WalletProfile:
    """
    Score a wallet using only matured trades before as_of.
    as_of controls the point-in-time cutoff — prevents future leakage in replays.
    """
    if as_of is None:
        as_of = int(time.time())

    cache_key = f"{address}:{as_of}"
    if use_cache:
        cached = _cache.get(cache_key)
        if cached is not None:
            return cached

    # Import here to avoid circular at module level
    from db import get_db

    maturity_cutoff = as_of - WALLET_MATURITY_WINDOW_S

    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT outcome_return, mfe, block_time
            FROM wallet_trades
            WHERE wallet=?
              AND matured=1
              AND block_time <= ?
            ORDER BY block_time DESC
            """,
            (address, maturity_cutoff),
        ).fetchall()

    profile = WalletProfile(address=address, as_of=as_of)

    if len(rows) < WALLET_MIN_MATURED_TRADES:
        _cache.set(cache_key, profile)
        return profile

    returns = [r["outcome_return"] for r in rows if r["outcome_return"] is not None]
    mfes = [r["mfe"] for r in rows if r["mfe"] is not None]

    if not returns:
        _cache.set(cache_key, profile)
        return profile

    n = len(returns)
    # Exponential recency weighting — more recent trades count more
    decay = 0.1
    weights = [math.exp(-decay * i) for i in range(n)]
    total_w = sum(weights)

    weighted_return = sum(r * w for r, w in zip(returns, weights)) / total_w
    avg_ret = sum(returns) / n
    avg_mfe = sum(mfes) / len(mfes) if mfes else 0.0
    wins = sum(1 for r in returns if r > 0)
    win_rate = wins / n

    # Composite score: weighted return + win rate bonus, capped 0..1
    raw_score = (weighted_return * 0.6 + win_rate * 0.4)
    score = max(0.0, min(1.0, (raw_score + 0.5)))  # shift so 0 = break-even

    profile.matured_trade_count = n
    profile.win_rate = win_rate
    profile.avg_return = avg_ret
    profile.avg_mfe = avg_mfe
    profile.recency_weighted_return = weighted_return
    profile.score = score

    _cache.set(cache_key, profile)
    return profile

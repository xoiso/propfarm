"""
Position sizing agent. Closed $300 bankroll only.
Never factors in owner reload capability.
"""

from dataclasses import dataclass
from typing import Optional

from config import (
    BANKROLL_USD,
    EXCEPTIONAL_MIN_COMBINED,
    EXCEPTIONAL_MIN_CORROBORATION,
    MAX_OPEN_POSITIONS,
    MAX_TOTAL_EXPOSURE_PCT,
    PROFIT_CHASER_MAX_SIZE,
    SIZE_EXCEPTIONAL_PCT,
    SIZE_LARGE_PCT,
    SIZE_MEDIUM,
    SIZE_MICRO,
    SIZE_SMALL,
    SNIPER_MAX_SIZE,
)


@dataclass
class PortfolioResult:
    recommended_size_usd: float = 0.0
    sizing_tier: str = "REJECTED"
    reject_reason: str = ""


def _current_exposure() -> float:
    """Sum of all OPEN position sizes from DB."""
    try:
        from db import get_db
        with get_db() as conn:
            row = conn.execute(
                """
                SELECT COALESCE(SUM(actual_size_usd), 0) as total
                FROM positions WHERE status IN ('OPEN','PARTIAL')
                """,
            ).fetchone()
            return float(row["total"]) if row else 0.0
    except Exception:
        return 0.0


def _open_position_count() -> int:
    try:
        from db import get_db
        with get_db() as conn:
            row = conn.execute(
                "SELECT COUNT(*) as n FROM positions WHERE status IN ('OPEN','PARTIAL')",
            ).fetchone()
            return int(row["n"]) if row else 0
    except Exception:
        return 0


def evaluate(
    combined_score: float,
    corroboration_score: float,
    strategy_mode: str,
    capacity_usd: float,
    reject_reason: str = "",
) -> PortfolioResult:
    result = PortfolioResult()

    if reject_reason:
        result.reject_reason = reject_reason
        return result

    # Portfolio-level gates
    n_open = _open_position_count()
    if n_open >= MAX_OPEN_POSITIONS:
        result.reject_reason = f"max positions ({MAX_OPEN_POSITIONS}) reached"
        return result

    exposure = _current_exposure()
    if exposure >= BANKROLL_USD * MAX_TOTAL_EXPOSURE_PCT:
        result.reject_reason = f"max exposure {MAX_TOTAL_EXPOSURE_PCT:.0%} reached"
        return result

    # Sizing tier selection
    remaining_capacity = min(capacity_usd, BANKROLL_USD - exposure)

    if combined_score >= EXCEPTIONAL_MIN_COMBINED and corroboration_score >= EXCEPTIONAL_MIN_CORROBORATION:
        tier = "EXCEPTIONAL"
        size = BANKROLL_USD * SIZE_EXCEPTIONAL_PCT
    elif combined_score >= 0.75:
        tier = "LARGE"
        size = BANKROLL_USD * SIZE_LARGE_PCT
    elif combined_score >= 0.60:
        tier = "MEDIUM"
        size = SIZE_MEDIUM
    elif combined_score >= 0.45:
        tier = "SMALL"
        size = SIZE_SMALL
    else:
        tier = "MICRO"
        size = SIZE_MICRO

    # Strategy mode caps
    if strategy_mode == "SNIPER":
        size = min(size, SNIPER_MAX_SIZE)
    elif strategy_mode == "PROFIT_CHASER":
        size = min(size, PROFIT_CHASER_MAX_SIZE)

    # Never exceed market capacity
    size = min(size, remaining_capacity)

    if size < SIZE_MICRO:
        result.reject_reason = f"size ${size:.2f} below minimum ${SIZE_MICRO}"
        return result

    result.recommended_size_usd = round(size, 2)
    result.sizing_tier = tier
    return result

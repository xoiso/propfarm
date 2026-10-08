"""
Edge discovery loop (Priority 11).
Runs once per day. Generates hypotheses from observed data.
70/30 discovery/validation split. Never uses future price for past decisions.
Permanently records rejected hypotheses.
"""

import time
from dataclasses import dataclass, field
from typing import Callable, Optional

from db import get_db


DISCOVERY_SPLIT = 0.70
MIN_SAMPLE_PER_CELL = 20


@dataclass
class Hypothesis:
    text: str
    feature_fn: Callable        # func(candidate_row) -> float
    split_fn: Callable          # func(feature_val) -> bool  (True = treatment)
    metric_fn: Callable         # func(outcome_return) -> float


@dataclass
class HypothesisResult:
    hypothesis: str
    discovery_result: str
    validation_result: str
    conclusion: str             # SUPPORTED / REJECTED / INSUFFICIENT_DATA
    n_discovery: int = 0
    n_validation: int = 0


def _load_closed_positions() -> list[dict]:
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT p.outcome_return, p.opened_at, p.strategy_mode,
                   c.curve_progress, c.discovery_source,
                   c.forensics_score, c.corroboration_score,
                   c.market_cap_usd, c.independent_sources
            FROM positions p
            JOIN candidates c ON p.candidate_id = c.id
            WHERE p.status = 'CLOSED' AND p.outcome_return IS NOT NULL
            ORDER BY p.opened_at ASC
            """,
        ).fetchall()
    return [dict(r) for r in rows]


def _already_rejected(hypothesis_text: str) -> bool:
    with get_db() as conn:
        row = conn.execute(
            "SELECT id FROM hypothesis_log WHERE hypothesis_text=? AND conclusion='REJECTED'",
            (hypothesis_text,),
        ).fetchone()
    return row is not None


def _log_hypothesis(result: HypothesisResult):
    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO hypothesis_log
            (ts, hypothesis_text, discovery_result, validation_result, conclusion)
            VALUES (?,?,?,?,?)
            """,
            (
                int(time.time()),
                result.hypothesis,
                result.discovery_result,
                result.validation_result,
                result.conclusion,
            ),
        )
        conn.commit()


def _test_hypothesis(
    hypothesis: Hypothesis,
    rows: list[dict],
) -> HypothesisResult:
    split_idx = int(len(rows) * DISCOVERY_SPLIT)
    discovery_rows = rows[:split_idx]
    validation_rows = rows[split_idx:]

    def test_rows(data: list[dict]) -> tuple[str, int, int]:
        treatment = [r for r in data if hypothesis.split_fn(hypothesis.feature_fn(r))]
        control = [r for r in data if not hypothesis.split_fn(hypothesis.feature_fn(r))]
        if len(treatment) < MIN_SAMPLE_PER_CELL or len(control) < MIN_SAMPLE_PER_CELL:
            return "INSUFFICIENT_DATA", len(treatment), len(control)
        t_metric = sum(hypothesis.metric_fn(r["outcome_return"]) for r in treatment) / len(treatment)
        c_metric = sum(hypothesis.metric_fn(r["outcome_return"]) for r in control) / len(control)
        result_str = f"treatment={t_metric:.3f} control={c_metric:.3f} delta={t_metric-c_metric:+.3f}"
        supported = t_metric > c_metric
        return f"{'POSITIVE' if supported else 'NEGATIVE'}: {result_str}", len(treatment), len(control)

    disc_result, n_disc_t, n_disc_c = test_rows(discovery_rows)
    val_result, n_val_t, n_val_c = test_rows(validation_rows)

    if "INSUFFICIENT_DATA" in disc_result or "INSUFFICIENT_DATA" in val_result:
        conclusion = "INSUFFICIENT_DATA"
    elif disc_result.startswith("POSITIVE") and val_result.startswith("POSITIVE"):
        conclusion = "SUPPORTED"
    else:
        conclusion = "REJECTED"

    return HypothesisResult(
        hypothesis=hypothesis.text,
        discovery_result=disc_result,
        validation_result=val_result,
        conclusion=conclusion,
        n_discovery=n_disc_t + n_disc_c,
        n_validation=n_val_t + n_val_c,
    )


# Pre-defined hypotheses
HYPOTHESES = [
    Hypothesis(
        text="curve_progress < 0.10 at discovery outperforms 0.10-0.30",
        feature_fn=lambda r: r["curve_progress"] or 0.0,
        split_fn=lambda v: v < 0.10,
        metric_fn=lambda ret: ret,
    ),
    Hypothesis(
        text="corroboration_score > 0.60 improves expectancy",
        feature_fn=lambda r: r["corroboration_score"] or 0.0,
        split_fn=lambda v: v > 0.60,
        metric_fn=lambda ret: ret,
    ),
    Hypothesis(
        text="HIGH_CONVICTION mode outperforms SNIPER mode",
        feature_fn=lambda r: 1.0 if r["strategy_mode"] == "HIGH_CONVICTION" else 0.0,
        split_fn=lambda v: v > 0.5,
        metric_fn=lambda ret: ret,
    ),
    Hypothesis(
        text="market_cap < 50k at entry outperforms 50k-200k",
        feature_fn=lambda r: r["market_cap_usd"] or 0.0,
        split_fn=lambda v: v < 50_000,
        metric_fn=lambda ret: ret,
    ),
    Hypothesis(
        text="PUMP_WS discovery outperforms HTTP poll sources",
        feature_fn=lambda r: 1.0 if r["discovery_source"] == "PUMP_WS" else 0.0,
        split_fn=lambda v: v > 0.5,
        metric_fn=lambda ret: ret,
    ),
]


def run_edge_discovery() -> list[HypothesisResult]:
    rows = _load_closed_positions()
    if len(rows) < MIN_SAMPLE_PER_CELL * 2:
        print(f"[EDGE] Insufficient data: {len(rows)} closed positions (need {MIN_SAMPLE_PER_CELL * 2})")
        return []

    results = []
    for hyp in HYPOTHESES:
        if _already_rejected(hyp.text):
            continue
        result = _test_hypothesis(hyp, rows)
        _log_hypothesis(result)
        results.append(result)
        print(f"[EDGE] {hyp.text}: {result.conclusion}")
        if result.conclusion == "SUPPORTED":
            print(f"  *** FLAG FOR OWNER REVIEW: {result.validation_result}")

    return results

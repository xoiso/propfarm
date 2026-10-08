"""
Runner analyzer (Priority 4).
For every closed position with >100% return: what was observable at discovery time?
Builds a discriminator on pre-run features. No hindsight — uses point-in-time data only.
"""

import time
from dataclasses import dataclass
from typing import Optional

from db import get_db


@dataclass
class RunnerFeatures:
    candidate_id: int
    curve_progress: float
    discovery_source: str
    wallet_score: float
    corroboration_score: float
    market_cap_at_entry: float
    forensics_score: float
    outcome_return: float
    is_runner: bool  # > 100% return


def load_runner_features(min_outcome: float = 1.0) -> list[RunnerFeatures]:
    """Load closed positions with pre-run features. Point-in-time only."""
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT p.outcome_return,
                   c.curve_progress, c.discovery_source, c.forensics_score,
                   c.corroboration_score, c.market_cap_usd, c.id as cid,
                   w.score as wallet_score
            FROM positions p
            JOIN candidates c ON p.candidate_id = c.id
            LEFT JOIN wallets w ON c.discovery_source = w.address
            WHERE p.status = 'CLOSED' AND p.outcome_return IS NOT NULL
            """,
        ).fetchall()

    features = []
    for row in rows:
        features.append(RunnerFeatures(
            candidate_id=row["cid"],
            curve_progress=row["curve_progress"] or 0.0,
            discovery_source=row["discovery_source"] or "",
            wallet_score=row["wallet_score"] or 0.0,
            corroboration_score=row["corroboration_score"] or 0.0,
            market_cap_at_entry=row["market_cap_usd"] or 0.0,
            forensics_score=row["forensics_score"] or 0.0,
            outcome_return=row["outcome_return"],
            is_runner=row["outcome_return"] >= min_outcome,
        ))
    return features


def discriminator_report(features: list[RunnerFeatures]) -> dict:
    """
    Compare mean feature values for runners vs non-runners.
    DO NOT use for live threshold changes — report only, human reviews first.
    """
    if not features:
        return {"error": "no data"}

    runners = [f for f in features if f.is_runner]
    non_runners = [f for f in features if not f.is_runner]

    if not runners:
        return {"error": f"no runners (need outcome > 100%) in {len(features)} positions"}

    def mean(vals):
        return sum(vals) / len(vals) if vals else 0.0

    fields = [
        ("curve_progress", lambda f: f.curve_progress),
        ("corroboration_score", lambda f: f.corroboration_score),
        ("forensics_score", lambda f: f.forensics_score),
        ("wallet_score", lambda f: f.wallet_score),
        ("market_cap_at_entry", lambda f: f.market_cap_at_entry),
    ]

    report = {
        "n_total": len(features),
        "n_runners": len(runners),
        "n_non_runners": len(non_runners),
        "runner_pct": len(runners) / len(features),
        "features": {},
    }

    for name, getter in fields:
        r_vals = [getter(f) for f in runners]
        nr_vals = [getter(f) for f in non_runners]
        report["features"][name] = {
            "runners_mean": mean(r_vals),
            "non_runners_mean": mean(nr_vals),
            "delta": mean(r_vals) - mean(nr_vals),
        }

    # Source breakdown
    source_counts: dict[str, dict[str, int]] = {}
    for f in features:
        src = f.discovery_source
        if src not in source_counts:
            source_counts[src] = {"runners": 0, "total": 0}
        source_counts[src]["total"] += 1
        if f.is_runner:
            source_counts[src]["runners"] += 1

    report["by_source"] = {
        src: {
            "runner_rate": v["runners"] / v["total"] if v["total"] else 0,
            "n": v["total"],
        }
        for src, v in source_counts.items()
    }

    return report


def print_runner_report():
    features = load_runner_features()
    report = discriminator_report(features)
    if "error" in report:
        print(f"[RUNNER] {report['error']}")
        return
    print(f"[RUNNER] {report['n_runners']}/{report['n_total']} runners ({report['runner_pct']:.0%})")
    for name, stats in report["features"].items():
        print(f"  {name}: runners={stats['runners_mean']:.3f} non={stats['non_runners_mean']:.3f} delta={stats['delta']:+.3f}")
    print("  By source:")
    for src, s in sorted(report["by_source"].items(), key=lambda x: -x[1]["runner_rate"]):
        print(f"    {src}: {s['runner_rate']:.0%} ({s['n']} trades)")

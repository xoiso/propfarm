"""
Source lead/lag analyzer (Priority 4).
Runs after N=100 candidates accumulate to measure which sources see mints earliest.
"""

import statistics
import time
from collections import defaultdict
from typing import Optional

from db import get_db


MIN_SAMPLE = 100
LEAD_THRESHOLD_MS = 5_000  # > 5s difference = meaningful lead


def analyze_source_leadlag() -> list[dict]:
    """
    For each source pair (A, B): compute median lead time A→B.
    Persist findings to source_scores table.
    Returns list of result dicts.
    """
    # Load all candidates and their discovery timestamps from the events table
    # We use the scout's first_seen data via the DB events table
    try:
        from agents.scout import get_first_seen_data
        first_seen = get_first_seen_data()
    except Exception:
        return []

    sources = list(first_seen.keys())
    if len(sources) < 2:
        return []

    results = []
    for i, src_a in enumerate(sources):
        for src_b in sources[i+1:]:
            mints_a = first_seen[src_a]
            mints_b = first_seen[src_b]
            common = set(mints_a.keys()) & set(mints_b.keys())
            if len(common) < 10:
                continue

            deltas = [mints_a[m] - mints_b[m] for m in common]
            # positive delta = B saw it first (A lags)
            # negative delta = A saw it first (A leads)
            median_delta = statistics.median(deltas)

            if abs(median_delta) > LEAD_THRESHOLD_MS / 1000:
                if median_delta < 0:
                    conclusion = "A_LEADS"  # A (src_a) sees it first
                else:
                    conclusion = "B_LEADS"  # B (src_b) sees it first
            else:
                # Check if they're mostly within a close window
                abs_deltas = [abs(d) for d in deltas]
                if statistics.median(abs_deltas) < 2.0:
                    conclusion = "CONCURRENT"
                else:
                    conclusion = "UNCORRELATED"

            result = {
                "source_a": src_a,
                "source_b": src_b,
                "median_lead_s": median_delta,
                "sample_n": len(common),
                "conclusion": conclusion,
            }
            results.append(result)

            try:
                with get_db() as conn:
                    conn.execute(
                        """
                        INSERT INTO source_scores
                        (ts, source_a, source_b, median_lead_ms, sample_n, conclusion)
                        VALUES (?,?,?,?,?,?)
                        """,
                        (
                            int(time.time()),
                            src_a, src_b,
                            median_delta * 1000,  # store as ms
                            len(common),
                            conclusion,
                        ),
                    )
                    conn.commit()
            except Exception:
                pass

    return results


def print_source_report():
    results = analyze_source_leadlag()
    if not results:
        print("[SOURCE] Insufficient data for lead/lag analysis")
        return
    for r in sorted(results, key=lambda x: abs(x["median_lead_s"]), reverse=True):
        a, b = r["source_a"], r["source_b"]
        med = r["median_lead_s"]
        n = r["sample_n"]
        c = r["conclusion"]
        print(f"  {a} vs {b}: {c}, median={med:+.1f}s, n={n}")

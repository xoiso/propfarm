# screen1500 — result (2026-09-29, run once)

Frozen 2026-09-29 00:04 UTC (protocol c34940f0..., rules in rules.json, pinned code + code hash); independent
pre-freeze review (no lookahead; 1 MAJOR + 7 MINOR fixed before freezing - see protocol.md); lookahead audit: 0
failures across all 1500 rules x 52 cutoffs; fast path = engine trade-for-trade on 60 rules x 3 markets before any
statistic; a "run started" record was written to the ledger before round 1.

## Verdict: NOTHING CONFIRMED
- Round 1 (2010-2017, NQ+ES): 5 of 1500 survive (fewer than luck alone would give: median pooled t -1.15, 90th
  percentile +0.57, best +2.52). Round 2 bar (Bonferroni, k = 5): pooled t >= 2.33.
- Round 2 (2018-2025, NQ+ES+RTY):

| rule | conditions | window | dir | trades | pooled t | NQ / ES / RTY net ($, 1 micro) | day_shuffle / random_dir | confirmed |
|---|---|---|---|---|---|---|---|---|
| 1213 | above 50-day avg + VIX in top 20% of its year | overnight 18:00-09:25 | long | 324 | **2.26** | +6,440 / +3,513 / +940 | 100% / 99.9% | no (bar 2.33) |
| 804 | week after options expiry + below 50-day avg | day | long | 451 | 0.83 | +4,899 / +1,774 / +1,889 | 86% / 93% | no |
| 1036 | 3-day return top 20% + steep VIX curve | day | long | 305 | 0.20 | +1,041 / -303 / +152 | 41% / 72% | no |
| 571 | Tuesday + negative stock-bond correlation | day | long | 768 | 0.15 | +2,571 / -58 / -952 | 33% / 74% | no |
| 284 | NR7 (narrowest range of 7 days) | day | long | 892 | 0.10 | +4,403 / -375 / -3,007 | 30% / 71% | no |

## What it says (post-hoc, descriptive)
- Before costs the 1500 rules average ~$0 per trade (median gross -$0.04; 49% of rules gross-positive - a coin flip)
  in every window, including the "outside the box" ones (moon, DST, cross-asset, overnight sessions). The ~$3 round
  trip is the whole median loss (median net -$2.92).
- The one near-miss (1213: long overnight when the index is above its 50-day average but VIX is high) fits the
  published overnight-drift / risk-premium story (the premium for holding stocks overnight is larger when fear is
  high), and beat both random tests in round 2, but missed the pre-set bar (t 2.26 < 2.33) and was weak in round 1.
  By the frozen rules it is NOT a candidate. It is also a long-only premium bet (gap risk against Lucid's loss limit).
  The only clean evidence left for it is data nobody has seen: forward (paper) trading, declared before it starts.

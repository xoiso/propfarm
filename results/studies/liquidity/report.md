# Liquidity & timing mechanisms (ICT / TJR / "reversal times") — result (2026-10-03): NOTHING CONFIRMED

Protocol frozen before running (`protocol.md`, sha256 a0220daf…, trials ledger `liquidity@v1`). `python
scripts/study_liquidity.py` -> `result.json`, `events.csv` (every sweep event with its outcome). NQ 17,964 and ES
16,612 sweep events; 151,690 / 155,316 clock trades.

## Part A — liquidity sweeps in the New York morning: no information, before or after costs
| level / outcome | NQ 2010-17 (discovery) | NQ 2018-25 | ES 2010-25 |
|---|---|---|---|
| prior-day H/L swept then reclaimed (reversal) | gross +0.02R, net -0.68R (n 830) | gross -0.03R | gross -0.16R |
| prior-day H/L broken and held (continuation) | gross -0.01R, net -0.55R | gross +0.02R | gross -0.03R |
| overnight H/L reclaim / acceptance | gross -0.01R / +0.04R | -0.03R / +0.01R | -0.08R / +0.02R |
| Asia H/L reclaim / acceptance | -0.02R / -0.03R | -0.07R / -0.04R | -0.13R / -0.07R |
| London H/L reclaim / acceptance | -0.01R / -0.02R | -0.04R / -0.04R | -0.10R / -0.00R |

(R = distance to a stop beyond the sweep wick; target 2R; exit by noon.) A 2R target is hit 25-33% of the time —
exactly what a coin-flip path gives (1/3) before costs. Sweeps of the levels these traders name carry no directional
information on NQ or ES, whether the level is reclaimed or accepted. Net results are far worse because the stops are
tight (median 1.5-28 points) and the ~1.1-point round trip is a large fraction of 1R. None of the 32 conditioned
subsets (SMT divergence with the other index, equal/stacked levels, before 10:00, with the daily trend) was even
positive net in discovery; the best gross figure was +0.15R on 201 events, which did not carry over.

## Part B — "best reversal times" (09:30, 10:00, 14:00, 20:00, 02:00)
- Partly true descriptively: the session's high or low prints within 5 minutes of 09:30 on 6.2% of days and of
  10:00 on 4.7%, vs 1.4% for an average half-hour clock (the well-known opening U-shape). 14:00 is slightly above
  average (2.1%); 20:00 (1.2%) and 02:00 (0.7%) are below average.
- Not tradeable: fading the prior 30-minute move at those clocks loses even before costs (gross -0.07R to -0.26R per
  trade) and is no better than fading at any other clock. You can't know at 09:30 which way the day's extreme will be.

## What it taught us
The "smart money" vocabulary describes real things (price does run stops at obvious levels; the open is where the day's
extremes cluster) but none of it predicts the next move on 15 years of NQ/ES 1-minute data. Its practical cost is the
tight stop: it turns a zero-information entry into a large loss after commissions and spread. Closed under this
version; consistent with sweep_reclaim@v2 and iso_levels@v1.

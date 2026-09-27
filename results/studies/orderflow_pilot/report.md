# Order-flow pilot — result (2026-09-27)

Protocol frozen before looking: `protocol.md` (sha256 1809bb57…, in the trials ledger). Run:
`python scripts/study_orderflow_pilot.py` -> `result.json`. Post-hoc explanations: `scripts/diag_orderflow_pilot.py`.

## Verdict: SIGNAL, NOT TRADABLE -> the order-flow direction is closed at 1-minute resolution
Per the frozen decision: buy no more trades data; flow may only enter a future family as a filter (new trials).

## Study A — who is aggressing (NQ trades, Jun-Aug 2025, 63 RTH days)
| feature | h (min) | daily IC | t | out-of-sample decile move (pts) | vs cost 1.10 |
|---|---|---|---|---|---|
| d1 (this minute's buy-sell imbalance) | 1 | -0.033 | -5.2 | +0.40 (delay: -0.19) | no |
| d1 | 5 | -0.025 | -4.3 | +0.58 (delay: +0.23) | no |
| d1 | 15 | -0.030 | -4.1 | +0.43 (delay: 0.00) | no |
| d5 (last 5 minutes) | 1 | -0.030 | -5.0 | +0.24 | no |
| big5 (>= 10-lot trades) | all | | <= 3.0 | | no signal |
| cvd (cumulative since open) | all | -0.07..-0.30 | -8..-10 | **artifact, see below** | — |

- Real but small: a minute of one-sided aggression is followed by a slight reversal. It shows up identically on
  mid-price (book) returns, so it is not bid/ask bounce. The best out-of-sample decile moves 0.2-0.6 pts; a
  round trip costs 1.10 pts. With a one-minute reaction delay most of it disappears.
- Big lots (>= 10 NQ) carry no extra information here.
- d5 at 30 minutes moved +1.86 pts per decile trade (delay +1.69), but its t is -2.58 — not significant after 24
  tests, on 3 months. Not chased (that would be data snooping); a separate pre-registered study on new data could.

## Study B — top-of-book imbalance (NQ bbo-1m, 2010-06 .. 2025-08, ~3,800 days)
Nothing. Imbalance at the minute snapshot predicts the next minute with t 7.9 over 15 years, but the sign flips
between years and the decile move is 0.006 pts — a 1-minute snapshot of the book is useless for us.

## Method flaw found and logged (corrections.jsonl)
The daily IC is biased for LEVEL features: anything cumulative since the open (cvd tracks the price since the
open, corr 0.34) shows a large negative IC even on a pure random walk (-0.38 at 30 min). cvd's "signal" was this
artifact; its out-of-sample decile trades went the other way. Overall verdict unchanged. `daily_ic` now carries
the warning and a regression test pins the bias.

## Side finding that matters more: our spread assumption is optimistic for NQ since 2020
NQ quoted spread in RTH (minute snapshots):

| year | median spread | share of minutes at 1 tick | mean spread | median size at best bid |
|---|---|---|---|---|
| 2010-2017 | 1 tick | 76-94% | 1.06-1.24 ticks | 11-31 contracts |
| 2018-2019 | 1 tick | 60-74% | 1.27-1.45 | 4-6 |
| 2020-2024 | 2 ticks | 6-26% | 1.80-2.44 | 2-3 |
| 2025 | 2 ticks | 4% | 2.65 | 2 |

`config/execution.yaml` assumes a 1-tick RTH spread (half a tick paid per side). If MNQ's book looks like NQ's,
a market round trip costs ~0.3-0.4 pts (~$0.55-0.80 per MNQ) more than modelled
(see `results/studies/capacity/cost_ladder.md`). No past verdict changes (all FAIL/NOT
CONFIRMED, and higher costs only hurt), but every future test and the capacity model need the real MNQ spread.
We have no MNQ book data. Next: a free quote for MNQ bbo-1m 2019-05..2025-08 (credit only, owner types yes).

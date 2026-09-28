# Day-hold study — result (2026-09-27)

Protocol frozen before running: `protocol.md` (sha256 5e083c8d…, in the trials ledger). Run:
`python scripts/study_day_hold.py` -> `result.json`. One MNQ micro, 18:00 reopen -> 16:44 flat, MNQX 2010-06..2025-08.

## Verdict: NO CANDIDATE (by the rule fixed in advance) -> closed, no variants tried

| rule | net $/day | Sharpe (full) | Sharpe 2010-17 / 2018-25 | max drawdown | EV per eval ($115 fee) | EV if every year were 2022 |
|---|---|---|---|---|---|---|
| always long | $7.69 | 0.44 | 0.62 / 0.52 | $12,529 | +$246 | -$75 |
| long above 200-day average | $6.30 | 0.49 | 0.42 / 0.61 | $6,905 | +$308 | -$115 |
| 120-day momentum, long/short | $1.52 | 0.09 | 0.17 / 0.09 | $15,696 | +$111 | +$125 |

- The bar was full-period Sharpe >= 0.5: always-long missed at 0.44, the 200-day filter at 0.49. (The full-period
  dollar Sharpe sits below both halves because NQ's price rose ~10x, so early and late dollar moves differ in size.)
- Costs no longer matter (~$2.69 a day against ~$300 daily swings at today's prices); what the position earns is the
  Nasdaq's drift. That is a bet on the market, not a trading edge: 2011, 2018 and 2022 were losing years, and in a
  2022-like year every eval loses money.
- Honest reading: the best thing found so far is "be long the Nasdaq during the Lucid day", worth roughly +$250-300
  per eval only if the next years look like 2010-2025. It does not meet our own bar and is not advanced.

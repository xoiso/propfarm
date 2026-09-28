# orb_x@v1: **FAIL**

_Run 20260928T060953Z_orb_x_v1 | code c474850a1c5a01d0 | data 6e1877dd850847a9 | research ['2010-06-08', '2025-08-28'] | vault from 2025-09-01_

## Hypothesis
REPLICATION (batch 6, frozen 2026-09-27 before any ES or RTY data existed here) of orb@v2 on other equity-index futures - identical rule code, grid and ablations; nothing re-tuned. A real effect should appear beyond NQ; one that lives only in NQ is likely noise. Candidate rule fixed now: PASS under kill criteria v5 on one market AND positive stitched-test net expectancy on the other. Tick note: rules round prices to 0.25 (the NQ/ES tick); RTY ticks 0.10, so RTY levels sit on a 0.25 grid (<= 0.15 pt off). Original hypothesis: Opening-range breakout. Hypothesis: the NY cash open concentrates institutional order flow; a break of the opening range means one side won the auction, and that imbalance tends to continue for the next 1-2 hours (momentum after price discovery). Conditions: (time-of-day window) + (range break trigger) + (volatility regime filter). Rules: OR = high/low of 09:30 to 09:30+N min. Stop orders 1 tick beyond each side, live until `until`. Stop: other side of OR | OR midpoint | 0.25 sigma. Target: 1R | 2R | none. Exit: N min after entry or 15:55. Optional trailing stop at 1R distance.

## Why it FAILED
- stitched test expectancy $-3.63/trade is not positive after costs
- stitched test t-stat -0.87 < 1.0
- loses money at 1.5x costs ($-5.98/trade)
- null test 'day_shuffle': beats only 36% of random alternatives
- null test 'random_direction': beats only 40% of random alternatives
- null test 'time_shift': beats only 10% of random alternatives
- parameter spike: only 26% of one-step perturbations profitable in test
- only 40% of traded walk-forward folds profitable
- catastrophic regime year=2018: 117 trades, t -2.21

## Stitched walk-forward TEST (the only evidence that counts)
- trades 458 | win rate 41% | expectancy $-3.63 | t -0.87 | PF 0.90
- gross $495.00 | costs $2,156.73 | NET $-1,661.72
- cost stress x1.5: $-5.98/trade
- folds: 26 total, 5 traded, 40% of traded profitable

## Back-to-back evals at 1 micro (INFORMATION under kill criteria v4 - a breach fails that eval only)
- lucid_pro_50k: BREACHED max loss hit intraday in eval #1 on 2024-02-20 | evals passed 0 of 1 started
- lucid_pro_50k_owner: BREACHED max loss hit intraday in eval #1 on 2024-02-20 | evals passed 0 of 1 started

## Eval readout (INFORMATION ONLY - economics; the verdict uses the hard constraint above)
- lucid_pro_50k: buying one eval after another through the test: 0 passed, 1 failed | starting on every 5th test day: pass 0% (median n/a trading days), fail 87%
- lucid_pro_50k_owner: buying one eval after another through the test: 0 passed, 1 failed | starting on every 5th test day: pass 0% (median n/a trading days), fail 87%

## Lucid eval gate: evals started every few test days, each must pass within the horizon (verdict under v4, information under v5)
- lucid_pro_50k: best size 30 micros -> pass 22%, fail 78%, median 2 trading days to pass (115 evals)
- lucid_pro_50k_owner: best size 6 micros -> pass 5%, fail 91%, median 14 trading days to pass (115 evals)

## Lucid money gate (v5, the verdict): expected $ per eval bought, bootstrapping the test days
- lucid_pro_50k: best size 6 micros (asap payouts) -> expected $-137.04 per eval (fee list), pass 19%
- lucid_pro_50k_owner: best size 8 micros (asap payouts) -> expected $-157.94 per eval (fee list), pass 13%

## Null tests (share of random alternatives beaten)
- day_shuffle: 36%
- random_direction: 40%
- time_shift: 10%

## Robustness and multiple testing
- one-step parameter perturbations profitable in test: 26%
- deflated Sharpe vs 26 family evaluations ever run: 0.00
- PBO over the full grid (research period): 0.00
- ledger before this run: 2781 trials, 25 family evaluations

## Ablations (component removed -> test expectancy)
- without vol_filter: $-4.08/trade (404 trades, 4 folds) vs $-3.63 with it
- without trailing_stop: $7.41/trade (72 trades, 1 folds) vs $-3.63 with it
- without profit_target: $-10.87/trade (232 trades, 2 folds) vs $-3.63 with it

## Regimes (stitched test)
| dimension | regime | trades | $/trade | t | PF |
|---|---|---|---|---|---|
| volatility | high | 79 | -2.27 | -0.22 | 0.94 |
| volatility | low | 185 | -0.34 | -0.06 | 0.99 |
| volatility | mid | 194 | -7.32 | -1.09 | 0.80 |
| trend_20d | down | 29 | 7.44 | 0.24 | 1.13 |
| trend_20d | range | 300 | -1.12 | -0.22 | 0.97 |
| trend_20d | up | 129 | -11.95 | -2.00 | 0.65 |
| session | ny | 458 | -3.63 | -0.87 | 0.90 |
| weekday | Friday | 88 | 12.94 | 1.22 | 1.38 |
| weekday | Monday | 88 | -5.16 | -0.75 | 0.82 |
| weekday | Thursday | 98 | -19.65 | -1.93 | 0.57 |
| weekday | Tuesday | 97 | -4.46 | -0.56 | 0.87 |
| weekday | Wednesday | 87 | 0.13 | 0.01 | 1.00 |
| year | 2018 | 117 | -9.68 | -2.21 | 0.62 |
| year | 2021 | 77 | -1.20 | -0.16 | 0.95 |
| year | 2022 | 42 | 8.12 | 0.35 | 1.15 |
| year | 2023 | 116 | 1.73 | 0.19 | 1.04 |
| year | 2024 | 88 | -13.68 | -1.26 | 0.71 |
| year | 2025 | 18 | 12.54 | 0.72 | 1.48 |
| direction | long | 247 | 1.40 | 0.25 | 1.05 |
| direction | short | 211 | -9.51 | -1.52 | 0.77 |

## Walk-forward folds
| fold | train | test | action | pick | train t | val $/trade | test trades | test net |
|---|---|---|---|---|---|---|---|---|
| 0 | 2010-06-08..2012-05-17 | 2012-11-12..2013-05-14 | stand aside (failed validation) | `{"or_min": 60, "until": "11:00", "stop": "or", "target": "r1", "exit": "15:55", "trail": "r1", "vol": "none"}` | -1.67 | -6.20 |  | n/a |
| 1 | 2010-12-01..2012-11-09 | 2013-05-15..2013-11-11 | stand aside (failed validation) | `{"or_min": 60, "until": "11:00", "stop": "half", "target": "none", "exit": "15:55", "trail": "none", "vol": "none"}` | -2.04 | -1.08 |  | n/a |
| 2 | 2011-05-30..2013-05-14 | 2013-11-12..2014-05-14 | stand aside (failed validation) | `{"or_min": 60, "until": "11:00", "stop": "half", "target": "none", "exit": "15:55", "trail": "none", "vol": "none"}` | -1.50 | -9.20 |  | n/a |
| 3 | 2011-11-22..2013-11-11 | 2014-05-15..2014-11-13 | stand aside (failed validation) | `{"or_min": 60, "until": "12:00", "stop": "half", "target": "none", "exit": "15:55", "trail": "none", "vol": "skip_high"}` | -2.08 | -8.99 |  | n/a |
| 4 | 2012-05-18..2014-05-14 | 2014-11-14..2015-05-13 | stand aside (failed validation) | `{"or_min": 5, "until": "11:00", "stop": "or", "target": "none", "exit": "15:55", "trail": "none", "vol": "skip_high"}` | -2.29 | -1.70 |  | n/a |
| 5 | 2012-11-12..2014-11-13 | 2015-05-14..2015-11-05 | stand aside (failed validation) | `{"or_min": 60, "until": "11:00", "stop": "or", "target": "r2", "exit": "120", "trail": "none", "vol": "skip_high"}` | -2.18 | -4.52 |  | n/a |
| 6 | 2013-05-15..2015-05-13 | 2015-11-06..2016-05-04 | stand aside (failed validation) | `{"or_min": 60, "until": "11:00", "stop": "or", "target": "r1", "exit": "15:55", "trail": "r1", "vol": "skip_high"}` | -2.34 | -3.95 |  | n/a |
| 7 | 2013-11-12..2015-11-05 | 2016-05-05..2016-10-27 | stand aside (failed validation) | `{"or_min": 60, "until": "11:00", "stop": "or", "target": "r1", "exit": "120", "trail": "none", "vol": "skip_high"}` | -2.03 | -7.93 |  | n/a |
| 8 | 2014-05-15..2016-05-04 | 2016-10-28..2017-04-26 | stand aside (failed validation) | `{"or_min": 60, "until": "12:00", "stop": "or", "target": "r1", "exit": "15:55", "trail": "none", "vol": "skip_high"}` | -1.59 | -5.54 |  | n/a |
| 9 | 2014-11-14..2016-10-27 | 2017-04-27..2017-10-19 | stand aside (failed validation) | `{"or_min": 60, "until": "11:00", "stop": "or", "target": "r1", "exit": "15:55", "trail": "none", "vol": "skip_high"}` | -1.32 | -3.21 |  | n/a |
| 10 | 2015-05-14..2017-04-26 | 2017-10-20..2018-04-18 | stand aside (failed validation) | `{"or_min": 60, "until": "12:00", "stop": "or", "target": "r1", "exit": "15:55", "trail": "none", "vol": "skip_high"}` | -1.73 | -3.16 |  | n/a |
| 11 | 2015-11-06..2017-10-19 | 2018-04-19..2018-10-10 | traded | `{"or_min": 60, "until": "12:00", "stop": "or", "target": "r1", "exit": "15:55", "trail": "none", "vol": "none"}` | -1.43 | 8.46 | 117 | -1,132.65 |
| 12 | 2016-05-05..2018-04-18 | 2018-10-11..2019-04-08 | stand aside (failed validation) | `{"or_min": 60, "until": "11:00", "stop": "or", "target": "r2", "exit": "15:55", "trail": "none", "vol": "none"}` | 0.22 | -9.29 |  | n/a |
| 13 | 2016-10-28..2018-10-10 | 2019-04-09..2019-10-02 | stand aside (failed validation) | `{"or_min": 60, "until": "12:00", "stop": "or", "target": "r2", "exit": "15:55", "trail": "none", "vol": "none"}` | -0.08 | -1.94 |  | n/a |
| 14 | 2017-04-27..2019-04-08 | 2019-10-03..2020-03-30 | stand aside (failed validation) | `{"or_min": 60, "until": "12:00", "stop": "or", "target": "r2", "exit": "15:55", "trail": "none", "vol": "none"}` | 0.04 | -7.09 |  | n/a |
| 15 | 2017-10-20..2019-10-02 | 2020-03-31..2020-09-23 | stand aside (failed validation) | `{"or_min": 60, "until": "12:00", "stop": "half", "target": "none", "exit": "15:55", "trail": "none", "vol": "none"}` | -0.01 | -17.57 |  | n/a |
| 16 | 2018-04-19..2020-03-30 | 2020-09-24..2021-03-22 | stand aside (failed validation) | `{"or_min": 60, "until": "11:00", "stop": "half", "target": "r1", "exit": "15:55", "trail": "r1", "vol": "none"}` | -0.92 | -4.43 |  | n/a |
| 17 | 2018-10-11..2020-09-23 | 2021-03-23..2021-09-14 | traded | `{"or_min": 60, "until": "11:00", "stop": "half", "target": "none", "exit": "15:55", "trail": "none", "vol": "skip_high"}` | -0.06 | 5.29 | 77 | -92.15 |
| 18 | 2019-04-09..2021-03-22 | 2021-09-15..2022-03-10 | stand aside (failed validation) | `{"or_min": 60, "until": "11:00", "stop": "half", "target": "none", "exit": "15:55", "trail": "none", "vol": "skip_high"}` | 0.65 | -1.20 |  | n/a |
| 19 | 2019-10-03..2021-09-14 | 2022-03-11..2022-09-05 | stand aside (failed validation) | `{"or_min": 60, "until": "11:00", "stop": "half", "target": "none", "exit": "15:55", "trail": "none", "vol": "skip_high"}` | 0.71 | -2.19 |  | n/a |
| 20 | 2020-03-31..2022-03-10 | 2022-09-06..2023-03-02 | traded | `{"or_min": 60, "until": "11:00", "stop": "half", "target": "none", "exit": "15:55", "trail": "none", "vol": "skip_high"}` | 0.86 | 43.18 | 77 | 694.10 |
| 21 | 2020-09-24..2022-09-05 | 2023-03-03..2023-08-25 | stand aside (failed validation) | `{"or_min": 60, "until": "12:00", "stop": "half", "target": "none", "exit": "15:55", "trail": "none", "vol": "none"}` | 1.54 | -1.54 |  | n/a |
| 22 | 2021-03-23..2023-03-02 | 2023-08-28..2024-02-21 | traded | `{"or_min": 60, "until": "12:00", "stop": "or", "target": "r2", "exit": "15:55", "trail": "none", "vol": "skip_high"}` | 1.56 | 2.82 | 115 | -1,386.13 |
| 23 | 2021-09-15..2023-08-25 | 2024-02-22..2024-08-16 | stand aside (failed validation) | `{"or_min": 60, "until": "12:00", "stop": "or", "target": "r2", "exit": "15:55", "trail": "none", "vol": "skip_high"}` | 1.49 | -12.05 |  | n/a |
| 24 | 2022-03-11..2024-02-21 | 2024-08-19..2025-02-12 | traded | `{"or_min": 60, "until": "12:00", "stop": "or", "target": "none", "exit": "15:55", "trail": "r1", "vol": "skip_high"}` | 1.09 | 4.05 | 72 | 255.10 |
| 25 | 2022-09-06..2024-08-16 | 2025-02-13..2025-08-08 | stand aside (failed validation) | `{"or_min": 60, "until": "11:00", "stop": "or", "target": "r2", "exit": "15:55", "trail": "r1", "vol": "none"}` | 0.78 | -5.09 |  | n/a |

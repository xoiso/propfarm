# orb_x@v1: **FAIL**

_Run 20260928T060257Z_orb_x_v1 | code c474850a1c5a01d0 | data 90aa78d913f0a729 | research ['2017-07-11', '2025-08-28'] | vault from 2025-09-01_

## Hypothesis
REPLICATION (batch 6, frozen 2026-09-27 before any ES or RTY data existed here) of orb@v2 on other equity-index futures - identical rule code, grid and ablations; nothing re-tuned. A real effect should appear beyond NQ; one that lives only in NQ is likely noise. Candidate rule fixed now: PASS under kill criteria v5 on one market AND positive stitched-test net expectancy on the other. Tick note: rules round prices to 0.25 (the NQ/ES tick); RTY ticks 0.10, so RTY levels sit on a 0.25 grid (<= 0.15 pt off). Original hypothesis: Opening-range breakout. Hypothesis: the NY cash open concentrates institutional order flow; a break of the opening range means one side won the auction, and that imbalance tends to continue for the next 1-2 hours (momentum after price discovery). Conditions: (time-of-day window) + (range break trigger) + (volatility regime filter). Rules: OR = high/low of 09:30 to 09:30+N min. Stop orders 1 tick beyond each side, live until `until`. Stop: other side of OR | OR midpoint | 0.25 sigma. Target: 1R | 2R | none. Exit: N min after entry or 15:55. Optional trailing stop at 1R distance.

## Why it FAILED
- stitched test expectancy $-5.53/trade is not positive after costs
- stitched test t-stat -1.17 < 1.0
- loses money at 1.5x costs ($-7.18/trade)
- null test 'day_shuffle': beats only 23% of random alternatives
- null test 'random_direction': beats only 28% of random alternatives
- null test 'time_shift': beats only 38% of random alternatives
- parameter spike: only 42% of one-step perturbations profitable in test
- catastrophic regime volatility=high: 152 trades, t -2.09
- catastrophic regime trend_20d=down: 52 trades, t -2.17
- catastrophic regime year=2020: 107 trades, t -2.10

## Stitched walk-forward TEST (the only evidence that counts)
- trades 325 | win rate 45% | expectancy $-5.53 | t -1.17 | PF 0.85
- gross $-725.75 | costs $1,071.00 | NET $-1,796.75
- cost stress x1.5: $-7.18/trade
- folds: 12 total, 4 traded, 75% of traded profitable

## Back-to-back evals at 1 micro (INFORMATION under kill criteria v4 - a breach fails that eval only)
- lucid_pro_50k: BREACHED max loss hit intraday in eval #1 on 2020-04-22 | evals passed 0 of 1 started
- lucid_pro_50k_owner: BREACHED max loss hit intraday in eval #1 on 2020-04-22 | evals passed 0 of 1 started

## Eval readout (INFORMATION ONLY - economics; the verdict uses the hard constraint above)
- lucid_pro_50k: buying one eval after another through the test: 0 passed, 1 failed | starting on every 5th test day: pass 0% (median n/a trading days), fail 5%
- lucid_pro_50k_owner: buying one eval after another through the test: 0 passed, 1 failed | starting on every 5th test day: pass 0% (median n/a trading days), fail 5%

## Lucid eval gate: evals started every few test days, each must pass within the horizon (verdict under v4, information under v5)
- lucid_pro_50k: best size 8 micros -> pass 24%, fail 75%, median 19 trading days to pass (89 evals)
- lucid_pro_50k_owner: best size 8 micros -> pass 24%, fail 75%, median 20 trading days to pass (89 evals)

## Lucid money gate (v5, the verdict): expected $ per eval bought, bootstrapping the test days
- lucid_pro_50k: best size 12 micros (asap payouts) -> expected $-54.74 per eval (fee list), pass 25%
- lucid_pro_50k_owner: best size 12 micros (cap payouts) -> expected $-92.95 per eval (fee list), pass 19%

## Null tests (share of random alternatives beaten)
- day_shuffle: 23%
- random_direction: 28%
- time_shift: 38%

## Robustness and multiple testing
- one-step parameter perturbations profitable in test: 42%
- deflated Sharpe vs 23 family evaluations ever run: 0.00
- PBO over the full grid (research period): 0.00
- ledger before this run: 1829 trials, 22 family evaluations

## Ablations (component removed -> test expectancy)
- without vol_filter: $2.70/trade (298 trades, 3 folds) vs $-5.53 with it
- without trailing_stop: $1.80/trade (203 trades, 3 folds) vs $-5.53 with it
- without profit_target: $-8.83/trade (325 trades, 4 folds) vs $-5.53 with it

## Regimes (stitched test)
| dimension | regime | trades | $/trade | t | PF |
|---|---|---|---|---|---|
| volatility | high | 152 | -17.01 | -2.09 | 0.67 |
| volatility | low | 102 | 15.55 | 2.56 | 1.90 |
| volatility | mid | 71 | -11.23 | -1.27 | 0.69 |
| trend_20d | down | 52 | -35.79 | -2.17 | 0.48 |
| trend_20d | range | 219 | 0.78 | 0.15 | 1.02 |
| trend_20d | up | 54 | -1.96 | -0.21 | 0.93 |
| session | ny | 325 | -5.53 | -1.17 | 0.85 |
| weekday | Friday | 61 | -12.23 | -1.17 | 0.69 |
| weekday | Monday | 66 | -5.30 | -0.51 | 0.85 |
| weekday | Thursday | 68 | 5.77 | 0.60 | 1.20 |
| weekday | Tuesday | 66 | -5.47 | -0.49 | 0.86 |
| weekday | Wednesday | 64 | -11.44 | -1.01 | 0.73 |
| year | 2019 | 5 | -21.15 | -2.43 | 0.05 |
| year | 2020 | 107 | -20.75 | -2.10 | 0.59 |
| year | 2021 | 131 | 1.11 | 0.16 | 1.03 |
| year | 2022 | 82 | 4.68 | 0.62 | 1.16 |
| direction | long | 165 | -5.78 | -0.87 | 0.85 |
| direction | short | 160 | -5.27 | -0.78 | 0.86 |

## Walk-forward folds
| fold | train | test | action | pick | train t | val $/trade | test trades | test net |
|---|---|---|---|---|---|---|---|---|
| 0 | 2017-07-11..2019-06-24 | 2019-12-18..2020-06-15 | traded | `{"or_min": 30, "until": "11:00", "stop": "or", "target": "r2", "exit": "15:55", "trail": "none", "vol": "none"}` | 0.37 | 2.72 | 105 | -2,514.75 |
| 1 | 2018-01-05..2019-12-17 | 2020-06-16..2020-12-08 | stand aside (failed validation) | `{"or_min": 30, "until": "11:00", "stop": "or", "target": "r2", "exit": "15:55", "trail": "none", "vol": "none"}` | 0.58 | -23.95 |  | n/a |
| 2 | 2018-07-03..2020-06-15 | 2020-12-09..2021-06-04 | traded | `{"or_min": 60, "until": "11:00", "stop": "or", "target": "r1", "exit": "15:55", "trail": "r1", "vol": "skip_high"}` | 0.60 | 5.54 | 66 | 443.05 |
| 3 | 2018-12-27..2020-12-08 | 2021-06-07..2021-11-29 | traded | `{"or_min": 60, "until": "11:00", "stop": "or", "target": "r1", "exit": "15:55", "trail": "r1", "vol": "skip_high"}` | 1.71 | 6.71 | 68 | 95.40 |
| 4 | 2019-06-25..2021-06-04 | 2021-11-30..2022-05-26 | traded | `{"or_min": 15, "until": "12:00", "stop": "or", "target": "r1", "exit": "15:55", "trail": "r1", "vol": "skip_high"}` | 1.96 | 4.22 | 86 | 179.55 |
| 5 | 2019-12-18..2021-11-29 | 2022-05-27..2022-11-18 | stand aside (failed validation) | `{"or_min": 15, "until": "12:00", "stop": "half", "target": "r2", "exit": "15:55", "trail": "none", "vol": "skip_high"}` | 2.04 | -3.16 |  | n/a |
| 6 | 2020-06-16..2022-05-26 | 2022-11-21..2023-05-17 | stand aside (failed validation) | `{"or_min": 15, "until": "12:00", "stop": "or", "target": "r1", "exit": "15:55", "trail": "r1", "vol": "none"}` | 1.97 | -1.07 |  | n/a |
| 7 | 2020-12-09..2022-11-18 | 2023-05-18..2023-11-09 | stand aside (failed validation) | `{"or_min": 15, "until": "11:00", "stop": "half", "target": "r2", "exit": "15:55", "trail": "none", "vol": "skip_high"}` | 1.66 | -5.31 |  | n/a |
| 8 | 2021-06-07..2023-05-17 | 2023-11-10..2024-05-08 | stand aside (failed validation) | `{"or_min": 30, "until": "11:00", "stop": "half", "target": "none", "exit": "15:55", "trail": "none", "vol": "skip_high"}` | 1.26 | -7.86 |  | n/a |
| 9 | 2021-11-30..2023-11-09 | 2024-05-09..2024-10-31 | stand aside (failed validation) | `{"or_min": 60, "until": "12:00", "stop": "or", "target": "r2", "exit": "15:55", "trail": "none", "vol": "skip_high"}` | 1.08 | -0.21 |  | n/a |
| 10 | 2022-05-27..2024-05-08 | 2024-11-01..2025-04-30 | stand aside (failed validation) | `{"or_min": 60, "until": "12:00", "stop": "or", "target": "r2", "exit": "15:55", "trail": "none", "vol": "skip_high"}` | 0.59 | -4.98 |  | n/a |
| 11 | 2022-11-21..2024-10-31 | 2025-05-01..2025-08-28 | stand aside (failed validation) | `{"or_min": 30, "until": "12:00", "stop": "or", "target": "r1", "exit": "15:55", "trail": "none", "vol": "skip_high"}` | 0.07 | -5.10 |  | n/a |

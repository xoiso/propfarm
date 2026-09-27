# orb@v2: **FAIL**

_Run 20260926T231919Z_orb_v2 | code f5b391aa186888b9 | data f7ee1ce394c25af2 | research ['2019-05-07', '2025-08-28'] | vault from 2025-09-01_

## Hypothesis
Opening-range breakout. Hypothesis: the NY cash open concentrates institutional order flow; a break of the opening range means one side won the auction, and that imbalance tends to continue for the next 1-2 hours (momentum after price discovery). Conditions: (time-of-day window) + (range break trigger) + (volatility regime filter). Rules: OR = high/low of 09:30 to 09:30+N min. Stop orders 1 tick beyond each side, live until `until`. Stop: other side of OR | OR midpoint | 0.25 sigma. Target: 1R | 2R | none. Exit: N min after entry or 15:55. Optional trailing stop at 1R distance.

## Why it FAILED
- null test 'time_shift': beats only 0% of random alternatives
- prop hard constraint lucid_pro_50k: max loss hit intraday in eval #2 on 2022-09-19 (after 1 passed eval(s))
- prop hard constraint lucid_pro_50k_owner: max loss hit intraday in eval #2 on 2022-09-19 (after 1 passed eval(s))

## Stitched walk-forward TEST (the only evidence that counts)
- trades 548 | win rate 48% | expectancy $9.75 | t 1.23 | PF 1.14
- gross $6,923.00 | costs $1,580.35 | NET $5,342.65
- cost stress x1.5: $8.31/trade
- folds: 7 total, 6 traded, 67% of traded profitable

## Prop-firm hard constraints (consecutive evals over the whole test; any breach = FAIL)
- lucid_pro_50k: BREACHED max loss hit intraday in eval #2 on 2022-09-19 | evals passed 1 of 2 started | median days to pass 137
- lucid_pro_50k_owner: BREACHED max loss hit intraday in eval #2 on 2022-09-19 | evals passed 1 of 2 started | median days to pass 137

## Null tests (share of random alternatives beaten)
- day_shuffle: 94%
- random_direction: 94%
- time_shift: 0%

## Robustness and multiple testing
- one-step parameter perturbations profitable in test: 63%
- deflated Sharpe vs 3 family evaluations ever run: 0.64
- PBO over the full grid (research period): 0.12
- ledger before this run: 120 trials, 2 family evaluations

## Ablations (component removed -> test expectancy)
- without vol_filter: $7.97/trade (557 trades, 5 folds) vs $9.75 with it
- without trailing_stop: $42.78/trade (102 trades, 2 folds) vs $9.75 with it
- without profit_target: $2.78/trade (417 trades, 4 folds) vs $9.75 with it

## Regimes (stitched test)
| dimension | regime | trades | $/trade | t | PF |
|---|---|---|---|---|---|
| volatility | high | 106 | 7.48 | 0.31 | 1.08 |
| volatility | low | 247 | 6.70 | 0.74 | 1.12 |
| volatility | mid | 195 | 14.85 | 1.08 | 1.22 |
| trend_20d | down | 52 | -33.12 | -1.12 | 0.68 |
| trend_20d | range | 369 | 17.05 | 1.71 | 1.26 |
| trend_20d | up | 127 | 6.08 | 0.46 | 1.10 |
| session | ny | 548 | 9.75 | 1.23 | 1.14 |
| weekday | Friday | 113 | 17.61 | 0.93 | 1.25 |
| weekday | Monday | 101 | -13.18 | -0.78 | 0.81 |
| weekday | Thursday | 116 | -0.18 | -0.01 | 1.00 |
| weekday | Tuesday | 109 | 52.09 | 2.85 | 1.99 |
| weekday | Wednesday | 109 | -8.92 | -0.59 | 0.88 |
| year | 2021 | 24 | 13.10 | 0.39 | 1.23 |
| year | 2022 | 143 | 14.25 | 0.81 | 1.19 |
| year | 2023 | 230 | 1.39 | 0.18 | 1.03 |
| year | 2024 | 113 | 12.23 | 0.69 | 1.17 |
| year | 2025 | 38 | 33.92 | 0.59 | 1.27 |
| direction | long | 288 | 8.36 | 0.84 | 1.13 |
| direction | short | 260 | 11.28 | 0.90 | 1.16 |

## Walk-forward folds
| fold | train | test | action | pick | train t | val $/trade | test trades | test net |
|---|---|---|---|---|---|---|---|---|
| 0 | 2019-05-07..2021-04-16 | 2021-10-12..2022-04-06 | traded | `{"or_min": 60, "until": "11:00", "stop": "or", "target": "none", "exit": "15:55", "trail": "r1", "vol": "skip_high"}` | 1.35 | 16.15 | 29 | 977.95 |
| 1 | 2019-10-30..2021-10-11 | 2022-04-07..2022-09-30 | traded | `{"or_min": 30, "until": "11:00", "stop": "or", "target": "r2", "exit": "15:55", "trail": "r1", "vol": "skip_high"}` | 1.82 | 3.50 | 81 | 1,467.55 |
| 2 | 2020-04-28..2022-04-06 | 2022-10-03..2023-03-29 | traded | `{"or_min": 60, "until": "12:00", "stop": "half", "target": "r2", "exit": "15:55", "trail": "none", "vol": "none"}` | 2.29 | 27.69 | 113 | -593.85 |
| 3 | 2020-10-21..2022-09-30 | 2023-03-30..2023-09-21 | traded | `{"or_min": 60, "until": "12:00", "stop": "half", "target": "r1", "exit": "15:55", "trail": "none", "vol": "skip_high"}` | 2.91 | 9.62 | 112 | 1,645.60 |
| 4 | 2021-04-19..2023-03-29 | 2023-09-22..2024-03-19 | traded | `{"or_min": 60, "until": "12:00", "stop": "half", "target": "r1", "exit": "15:55", "trail": "none", "vol": "skip_high"}` | 3.53 | 14.69 | 111 | -1,473.95 |
| 5 | 2021-10-12..2023-09-21 | 2024-03-20..2024-09-12 | stand aside (failed validation) | `{"or_min": 60, "until": "12:00", "stop": "half", "target": "r1", "exit": "15:55", "trail": "none", "vol": "skip_high"}` | 3.52 | -13.28 |  | n/a |
| 6 | 2022-04-07..2024-03-19 | 2024-09-13..2025-03-11 | traded | `{"or_min": 30, "until": "12:00", "stop": "or", "target": "none", "exit": "15:55", "trail": "none", "vol": "skip_high"}` | 2.19 | 53.57 | 102 | 3,319.35 |

## Correction 2026-09-26 (time_shift placebo bug)
The original time_shift placebo leaked the future (moved entries earlier). Re-measured on the same test trades with forward-only shifts: time_shift 0% -> 98%. Verdict under the frozen rules: **FAIL** (was FAIL).
- prop hard constraint lucid_pro_50k: max loss hit intraday in eval #2 on 2022-09-19 (after 1 passed eval(s))
- prop hard constraint lucid_pro_50k_owner: max loss hit intraday in eval #2 on 2022-09-19 (after 1 passed eval(s))

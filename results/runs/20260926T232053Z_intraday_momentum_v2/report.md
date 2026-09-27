# intraday_momentum@v2: **FAIL**

_Run 20260926T232053Z_intraday_momentum_v2 | code f5b391aa186888b9 | data f7ee1ce394c25af2 | research ['2019-05-07', '2025-08-28'] | vault from 2025-09-01_

## Hypothesis
First-half-hour -> last-half-hour momentum (Gao, Han, Li & Zhou 2018, 'Market intraday momentum'). Hypothesis: the morning return carries information (overnight news absorbed at the open); late-day rebalancing/hedging and informed traders push in the same direction into the close. Conditions: (morning return beyond a volatility-scaled threshold) + (optional late-session confirmation: the half hour before entry moved the same way) + (volatility regime filter). Rules: r = price(10:00) vs reference (prior cash close | 09:30 open). At `entry` go with sign(r) if |r| >= thr x sigma. Hard stop stop_sig x sigma_pts. Exit 16:00.

## Why it FAILED
- stitched test t-stat 0.35 < 1.0
- null test 'day_shuffle': beats only 66% of random alternatives
- null test 'random_direction': beats only 86% of random alternatives
- null test 'time_shift': beats only 28% of random alternatives
- parameter spike: only 33% of one-step perturbations profitable in test

## Stitched walk-forward TEST (the only evidence that counts)
- trades 126 | win rate 48% | expectancy $2.33 | t 0.35 | PF 1.08
- gross $603.50 | costs $309.95 | NET $293.55
- cost stress x1.5: $1.10/trade
- folds: 7 total, 2 traded, 50% of traded profitable

## Prop-firm hard constraints (consecutive evals over the whole test; any breach = FAIL)
- lucid_pro_50k: no breach | evals passed 0 of 1 started
- lucid_pro_50k_owner: no breach | evals passed 0 of 1 started

## Null tests (share of random alternatives beaten)
- day_shuffle: 66%
- random_direction: 86%
- time_shift: 28%

## Robustness and multiple testing
- one-step parameter perturbations profitable in test: 33%
- deflated Sharpe vs 4 family evaluations ever run: 0.24
- PBO over the full grid (research period): 0.19
- ledger before this run: 984 trials, 3 family evaluations

## Ablations (component removed -> test expectancy)
- vol_filter: not used by the selected variants (nothing to remove)
- threshold: not used by the selected variants (nothing to remove)
- without late_confirm: $-3.33/trade (241 trades, 2 folds) vs $2.33 with it

## Regimes (stitched test)
| dimension | regime | trades | $/trade | t | PF |
|---|---|---|---|---|---|
| volatility | high | 8 | 10.61 | 0.61 | 1.71 |
| volatility | low | 79 | 5.10 | 0.64 | 1.20 |
| volatility | mid | 39 | -4.99 | -0.36 | 0.86 |
| trend_20d | down | 6 | 56.30 | 1.56 | 5.60 |
| trend_20d | range | 80 | -1.82 | -0.21 | 0.94 |
| trend_20d | up | 40 | 2.52 | 0.23 | 1.10 |
| session | ny | 126 | 2.33 | 0.35 | 1.08 |
| weekday | Friday | 28 | -21.51 | -1.85 | 0.41 |
| weekday | Monday | 24 | 11.41 | 0.73 | 1.50 |
| weekday | Thursday | 27 | 13.39 | 0.91 | 1.58 |
| weekday | Tuesday | 25 | -23.64 | -2.09 | 0.32 |
| weekday | Wednesday | 22 | 38.70 | 2.06 | 3.03 |
| year | 2023 | 103 | 4.68 | 0.67 | 1.19 |
| year | 2024 | 23 | -8.18 | -0.43 | 0.79 |
| direction | long | 74 | -0.42 | -0.05 | 0.98 |
| direction | short | 52 | 6.25 | 0.55 | 1.22 |

## Walk-forward folds
| fold | train | test | action | pick | train t | val $/trade | test trades | test net |
|---|---|---|---|---|---|---|---|---|
| 0 | 2019-05-07..2021-04-16 | 2021-10-12..2022-04-06 | stand aside (failed validation) | `{"ref": "open", "entry": "15:30", "thr": 0.0, "stop_sig": 0.25, "confirm": "none", "vol": "none"}` | 1.34 | -7.85 |  | n/a |
| 1 | 2019-10-30..2021-10-11 | 2022-04-07..2022-09-30 | stand aside (failed validation) | `{"ref": "open", "entry": "15:30", "thr": 0.0, "stop_sig": 0.25, "confirm": "none", "vol": "none"}` | 0.70 | -7.41 |  | n/a |
| 2 | 2020-04-28..2022-04-06 | 2022-10-03..2023-03-29 | stand aside (failed validation) | `{"ref": "open", "entry": "15:00", "thr": 0.0, "stop_sig": 0.25, "confirm": "late", "vol": "none"}` | 1.64 | -2.59 |  | n/a |
| 3 | 2020-10-21..2022-09-30 | 2023-03-30..2023-09-21 | traded | `{"ref": "open", "entry": "15:00", "thr": 0.0, "stop_sig": 0.5, "confirm": "late", "vol": "none"}` | 1.02 | 10.97 | 62 | 585.60 |
| 4 | 2021-04-19..2023-03-29 | 2023-09-22..2024-03-19 | traded | `{"ref": "open", "entry": "15:00", "thr": 0.0, "stop_sig": 0.5, "confirm": "late", "vol": "none"}` | 1.28 | 9.45 | 64 | -292.05 |
| 5 | 2021-10-12..2023-09-21 | 2024-03-20..2024-09-12 | stand aside (failed validation) | `{"ref": "prev_close", "entry": "15:00", "thr": 0.0, "stop_sig": 0.5, "confirm": "late", "vol": "none"}` | 2.56 | -0.90 |  | n/a |
| 6 | 2022-04-07..2024-03-19 | 2024-09-13..2025-03-11 | stand aside (failed validation) | `{"ref": "prev_close", "entry": "15:00", "thr": 0.25, "stop_sig": 0.25, "confirm": "none", "vol": "none"}` | 1.98 | -11.22 |  | n/a |

## Correction 2026-09-26 (time_shift placebo bug)
The original time_shift placebo leaked the future (moved entries earlier). Re-measured on the same test trades with forward-only shifts: time_shift 28% -> 92%. Verdict under the frozen rules: **FAIL** (was FAIL).
- stitched test t-stat 0.35 < 1.0
- null test 'day_shuffle': beats only 66% of random alternatives
- null test 'random_direction': beats only 86% of random alternatives
- parameter spike: only 33% of one-step perturbations profitable in test

# iv_walls@v2: **INCONCLUSIVE**

_Run 20260926T232137Z_iv_walls_v2 | code f5b391aa186888b9 | data f7ee1ce394c25af2 | research ['2019-05-07', '2025-08-28'] | vault from 2025-09-01_

## Hypothesis
IV walls (volatility expected-move bands) - fade the band edges. Source idea: a trader's "IV walls" = expected-move band around the prior settle, sized from volatility, set at ~90% confidence (z = 1.645). Rule: short a tag of the upper wall, buy a tag of the lower wall, stop just outside. Hypothesis: daily ranges are bounded by volatility; when price reaches an extreme of its expected range it has used up its "budget" and tends to revert. Counter-hypothesis: touching the band is itself evidence of a trend or news day, where fades get run over. Versions: vol_source="hv" - historical (realized) volatility from past daily closes (free, uses our data) vol_source="vxn" - implied volatility from the VXN index (needs VXN daily history in the store) No lookahead: volatility and anchor use only closed prior days; orders are placed at the day's start.

## Why it did not PASS
- deflated Sharpe 0.79 below PASS bar 0.95
- robustness 0.61 below PASS bar 0.7

## Stitched walk-forward TEST (the only evidence that counts)
- trades 104 | win rate 62% | expectancy $11.07 | t 2.16 | PF 1.57
- gross $1,360.00 | costs $208.80 | NET $1,151.20
- cost stress x1.5: $10.07/trade
- folds: 7 total, 6 traded, 83% of traded profitable

## Prop-firm hard constraints (consecutive evals over the whole test; any breach = FAIL)
- lucid_pro_50k: no breach | evals passed 0 of 1 started
- lucid_pro_50k_owner: no breach | evals passed 0 of 1 started

## Null tests (share of random alternatives beaten)
- day_shuffle: 100%
- random_direction: 100%
- time_shift: 100%

## Robustness and multiple testing
- one-step parameter perturbations profitable in test: 61%
- deflated Sharpe vs 6 family evaluations ever run: 0.79
- PBO over the full grid (research period): 0.00
- ledger before this run: 1228 trials, 5 family evaluations

## Ablations (component removed -> test expectancy)
- without rth_only: $8.33/trade (64 trades, 3 folds) vs $11.07 with it

## Regimes (stitched test)
| dimension | regime | trades | $/trade | t | PF |
|---|---|---|---|---|---|
| volatility | high | 32 | 14.68 | 1.29 | 1.62 |
| volatility | low | 48 | 10.33 | 1.70 | 1.67 |
| volatility | mid | 24 | 7.73 | 0.70 | 1.36 |
| trend_20d | down | 12 | 39.51 | 2.48 | 4.22 |
| trend_20d | range | 63 | 0.38 | 0.05 | 1.01 |
| trend_20d | up | 29 | 22.52 | 3.27 | 3.48 |
| session | asia | 1 | -37.20 | n/a | 0.00 |
| session | london | 2 | -18.70 | -0.36 | 0.47 |
| session | ny | 101 | 12.14 | 2.34 | 1.64 |
| weekday | Friday | 20 | 9.01 | 0.84 | 1.50 |
| weekday | Monday | 12 | 11.32 | 0.68 | 1.53 |
| weekday | Sunday | 1 | -37.20 | n/a | 0.00 |
| weekday | Thursday | 24 | 20.77 | 1.90 | 2.34 |
| weekday | Tuesday | 21 | 19.85 | 1.81 | 2.28 |
| weekday | Wednesday | 26 | -1.65 | -0.16 | 0.94 |
| year | 2021 | 8 | 6.86 | 0.47 | 1.48 |
| year | 2022 | 28 | 11.93 | 1.03 | 1.51 |
| year | 2023 | 17 | 11.06 | 1.09 | 1.74 |
| year | 2024 | 43 | 8.94 | 1.18 | 1.47 |
| year | 2025 | 8 | 23.71 | 0.96 | 2.05 |
| direction | long | 62 | 22.50 | 3.44 | 2.48 |
| direction | short | 42 | -5.80 | -0.77 | 0.77 |

## Walk-forward folds
| fold | train | test | action | pick | train t | val $/trade | test trades | test net |
|---|---|---|---|---|---|---|---|---|
| 0 | 2019-05-07..2021-04-16 | 2021-10-12..2022-04-06 | traded | `{"z": 2.0, "lookback": 10, "stop_sigma": 0.15, "target": "r1", "session": "all"}` | 0.96 | 12.01 | 18 | 386.65 |
| 1 | 2019-10-30..2021-10-11 | 2022-04-07..2022-09-30 | traded | `{"z": 2.0, "lookback": 10, "stop_sigma": 0.15, "target": "r1", "session": "all"}` | 1.42 | 21.48 | 10 | 195.50 |
| 2 | 2020-04-28..2022-04-06 | 2022-10-03..2023-03-29 | traded | `{"z": 2.0, "lookback": 10, "stop_sigma": 0.15, "target": "r1", "session": "all"}` | 2.75 | 19.55 | 16 | -148.70 |
| 3 | 2020-10-21..2022-09-30 | 2023-03-30..2023-09-21 | stand aside (failed validation) | `{"z": 2.0, "lookback": 10, "stop_sigma": 0.15, "target": "r1", "session": "all"}` | 3.05 | -9.29 |  | n/a |
| 4 | 2021-04-19..2023-03-29 | 2023-09-22..2024-03-19 | traded | `{"z": 2.0, "lookback": 10, "stop_sigma": 0.15, "target": "r1", "session": "rth"}` | 2.29 | 11.77 | 18 | 89.65 |
| 5 | 2021-10-12..2023-09-21 | 2024-03-20..2024-09-12 | traded | `{"z": 2.0, "lookback": 10, "stop_sigma": 0.15, "target": "r1", "session": "rth"}` | 2.20 | 4.98 | 20 | 152.75 |
| 6 | 2022-04-07..2024-03-19 | 2024-09-13..2025-03-11 | traded | `{"z": 2.0, "lookback": 10, "stop_sigma": 0.15, "target": "r1", "session": "rth"}` | 1.17 | 7.64 | 22 | 475.35 |

## Correction 2026-09-26 (time_shift placebo bug)
The original time_shift placebo leaked the future (moved entries earlier). Re-measured on the same test trades with forward-only shifts: time_shift 100% -> 100%. Verdict under the frozen rules: **INCONCLUSIVE** (was INCONCLUSIVE).
- deflated Sharpe 0.79 below PASS bar 0.95
- robustness 0.61 below PASS bar 0.7

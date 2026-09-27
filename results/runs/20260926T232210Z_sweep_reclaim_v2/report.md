# sweep_reclaim@v2: **FAIL**

_Run 20260926T232210Z_sweep_reclaim_v2 | code f5b391aa186888b9 | data f7ee1ce394c25af2 | research ['2019-05-07', '2025-08-28'] | vault from 2025-09-01_

## Hypothesis
Sweep & reclaim - v1 mechanical translation of Iso's discretionary rules (see memory notes, 2026-09-19). Hypothesis: stops rest just beyond obvious swing points. When price runs those stops ("sweep") and immediately closes back inside ("reclaim"), the move was liquidity-driven, not a real breakdown, and tends to reverse. Trading it in the direction of the higher-timeframe structure should add edge. Long setup (short is the mirror): 1. Bias (1h): the latest confirmed 1h swing low is HIGHER than the one before ("new lows respecting older lows"). 2. Level (15m): the latest confirmed 15m swing low. 3. Sweep + reclaim (15m): within the last `sweep_bars` bars price traded BELOW the level, and this bar closes back ABOVE level + reclaim_atr * ATR (first such close only). 4. Entry: stop order 1 tick above this bar's high ("break of the prior bar's high"), valid for one 15m bar. 5. Stop: 1 tick below the sweep low. Target: target_r x risk. Everything flat by 16:50 ET. No lookahead: swing points are only known `pivot_k` bars after they print; 1h bars are only used once closed.

## Why it FAILED
- stitched test t-stat 0.03 < 1.0
- loses money at 1.5x costs ($-1.48/trade)
- null test 'day_shuffle': beats only 78% of random alternatives
- null test 'random_direction': beats only 84% of random alternatives
- parameter spike: only 47% of one-step perturbations profitable in test
- prop hard constraint lucid_pro_50k: max loss hit intraday in eval #1 on 2022-06-23 (after 0 passed eval(s))
- prop hard constraint lucid_pro_50k_owner: max loss hit intraday in eval #1 on 2022-06-23 (after 0 passed eval(s))

## Stitched walk-forward TEST (the only evidence that counts)
- trades 801 | win rate 39% | expectancy $0.12 | t 0.03 | PF 1.00
- gross $2,649.50 | costs $2,554.70 | NET $94.80
- cost stress x1.5: $-1.48/trade
- folds: 7 total, 3 traded, 67% of traded profitable

## Prop-firm hard constraints (consecutive evals over the whole test; any breach = FAIL)
- lucid_pro_50k: BREACHED max loss hit intraday in eval #1 on 2022-06-23 | evals passed 0 of 1 started
- lucid_pro_50k_owner: BREACHED max loss hit intraday in eval #1 on 2022-06-23 | evals passed 0 of 1 started

## Null tests (share of random alternatives beaten)
- day_shuffle: 78%
- random_direction: 84%
- time_shift: 100%

## Robustness and multiple testing
- one-step parameter perturbations profitable in test: 47%
- deflated Sharpe vs 7 family evaluations ever run: 0.09
- PBO over the full grid (research period): 0.37
- ledger before this run: 1300 trials, 6 family evaluations

## Ablations (component removed -> test expectancy)
- htf_bias: not used by the selected variants (nothing to remove)
- without ny_session: $3.73/trade (322 trades, 1 folds) vs $0.12 with it
- reclaim_buffer: not used by the selected variants (nothing to remove)

## Regimes (stitched test)
| dimension | regime | trades | $/trade | t | PF |
|---|---|---|---|---|---|
| volatility | high | 247 | -0.53 | -0.06 | 0.99 |
| volatility | low | 325 | -2.51 | -0.56 | 0.92 |
| volatility | mid | 229 | 4.55 | 0.61 | 1.11 |
| trend_20d | down | 121 | 2.72 | 0.19 | 1.04 |
| trend_20d | range | 515 | 2.09 | 0.43 | 1.05 |
| trend_20d | up | 165 | -7.94 | -1.30 | 0.78 |
| session | asia | 198 | -0.83 | -0.17 | 0.97 |
| session | london | 212 | -4.81 | -0.74 | 0.88 |
| session | ny | 391 | 3.27 | 0.46 | 1.06 |
| weekday | Friday | 127 | 0.40 | 0.04 | 1.01 |
| weekday | Monday | 159 | -13.60 | -1.61 | 0.72 |
| weekday | Sunday | 24 | -23.24 | -1.67 | 0.44 |
| weekday | Thursday | 173 | -2.18 | -0.25 | 0.95 |
| weekday | Tuesday | 153 | 5.78 | 0.65 | 1.15 |
| weekday | Wednesday | 165 | 13.68 | 1.50 | 1.35 |
| year | 2022 | 339 | 0.78 | 0.11 | 1.01 |
| year | 2023 | 350 | -3.30 | -0.78 | 0.90 |
| year | 2024 | 69 | 0.26 | 0.02 | 1.01 |
| year | 2025 | 43 | 22.51 | 0.85 | 1.35 |
| direction | long | 397 | 1.54 | 0.27 | 1.03 |
| direction | short | 404 | -1.27 | -0.23 | 0.97 |

## Walk-forward folds
| fold | train | test | action | pick | train t | val $/trade | test trades | test net |
|---|---|---|---|---|---|---|---|---|
| 0 | 2019-05-07..2021-04-16 | 2021-10-12..2022-04-06 | stand aside (failed validation) | `{"pivot_k": 3, "reclaim_atr": 0.0, "target_r": 2.0, "use_bias": false, "session": "all"}` | 1.70 | -1.60 |  | n/a |
| 1 | 2019-10-30..2021-10-11 | 2022-04-07..2022-09-30 | traded | `{"pivot_k": 3, "reclaim_atr": 0.0, "target_r": 2.0, "use_bias": false, "session": "all"}` | 1.52 | 7.87 | 339 | 265.45 |
| 2 | 2020-04-28..2022-04-06 | 2022-10-03..2023-03-29 | stand aside (failed validation) | `{"pivot_k": 3, "reclaim_atr": 0.25, "target_r": 2.0, "use_bias": true, "session": "all"}` | 0.67 | -10.47 |  | n/a |
| 3 | 2020-10-21..2022-09-30 | 2023-03-30..2023-09-21 | traded | `{"pivot_k": 2, "reclaim_atr": 0.0, "target_r": 2.0, "use_bias": false, "session": "all"}` | 1.37 | 2.01 | 350 | -1,156.50 |
| 4 | 2021-04-19..2023-03-29 | 2023-09-22..2024-03-19 | stand aside (failed validation) | `{"pivot_k": 2, "reclaim_atr": 0.0, "target_r": 2.0, "use_bias": false, "session": "all"}` | 1.71 | -3.30 |  | n/a |
| 5 | 2021-10-12..2023-09-21 | 2024-03-20..2024-09-12 | stand aside (failed validation) | `{"pivot_k": 2, "reclaim_atr": 0.0, "target_r": 2.0, "use_bias": false, "session": "all"}` | 1.75 | -4.61 |  | n/a |
| 6 | 2022-04-07..2024-03-19 | 2024-09-13..2025-03-11 | traded | `{"pivot_k": 3, "reclaim_atr": 0.0, "target_r": 1.0, "use_bias": false, "session": "ny"}` | 1.37 | 14.40 | 112 | 985.85 |

## Correction 2026-09-26 (time_shift placebo bug)
The original time_shift placebo leaked the future (moved entries earlier). Re-measured on the same test trades with forward-only shifts: time_shift 100% -> 100%. Verdict under the frozen rules: **FAIL** (was FAIL).
- stitched test t-stat 0.03 < 1.0
- loses money at 1.5x costs ($-1.48/trade)
- null test 'day_shuffle': beats only 78% of random alternatives
- null test 'random_direction': beats only 84% of random alternatives
- parameter spike: only 47% of one-step perturbations profitable in test
- prop hard constraint lucid_pro_50k: max loss hit intraday in eval #1 on 2022-06-23 (after 0 passed eval(s))
- prop hard constraint lucid_pro_50k_owner: max loss hit intraday in eval #1 on 2022-06-23 (after 0 passed eval(s))

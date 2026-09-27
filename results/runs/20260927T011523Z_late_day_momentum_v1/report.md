# late_day_momentum@v1: **FAIL**

_Run 20260927T011523Z_late_day_momentum_v1 | code 9469e841b1fef3f5 | data f7ee1ce394c25af2 | research ['2019-05-07', '2025-08-28'] | vault from 2025-09-01_

## Hypothesis
Market intraday momentum from hedging demand (Baltussen, Da, Lammers & Martens 2021, 'Hedging demand and market intraday momentum', JFE). Hypothesis: option dealers (short gamma) and leveraged ETFs rebalance in the direction of the day's move near the close, so the return from the prior close (or today's open) to late afternoon predicts the return into the close. Differs from intraday_momentum (Gao et al.: first half hour). Rules: r = last price at `entry` vs `ref` (prior 16:00 cash close | today's 09:30 open). If |r| >= thr x sigma go with sign(r) at `entry` (market); exit at `exit`. Hard stop 0.5 x sigma_pts.

## Why it FAILED
- stitched test expectancy $-3.43/trade is not positive after costs
- stitched test t-stat -0.91 < 1.0
- loses money at 1.5x costs ($-4.53/trade)
- null test 'day_shuffle': beats only 32% of random alternatives
- null test 'random_direction': beats only 42% of random alternatives
- null test 'time_shift': beats only 16% of random alternatives
- parameter spike: only 33% of one-step perturbations profitable in test
- catastrophic regime weekday=Tuesday: 41 trades, t -2.29
- catastrophic regime year=2023: 120 trades, t -2.22

## Stitched walk-forward TEST (the only evidence that counts)
- trades 218 | win rate 44% | expectancy $-3.43 | t -0.91 | PF 0.85
- gross $-269.00 | costs $479.60 | NET $-748.60
- cost stress x1.5: $-4.53/trade
- folds: 8 total, 2 traded, 50% of traded profitable

## Prop-firm hard constraints (consecutive evals over the whole test; any breach = FAIL)
- lucid_pro_50k: no breach | evals passed 0 of 1 started
- lucid_pro_50k_owner: no breach | evals passed 0 of 1 started

## Null tests (share of random alternatives beaten)
- day_shuffle: 32%
- random_direction: 42%
- time_shift: 16%

## Robustness and multiple testing
- one-step parameter perturbations profitable in test: 33%
- deflated Sharpe vs 10 family evaluations ever run: 0.01
- PBO over the full grid (research period): 0.18
- ledger before this run: 1428 trials, 9 family evaluations

## Ablations (component removed -> test expectancy)
- without threshold: $4.05/trade (122 trades, 1 folds) vs $-3.43 with it

## Regimes (stitched test)
| dimension | regime | trades | $/trade | t | PF |
|---|---|---|---|---|---|
| volatility | high | 52 | 12.79 | 1.20 | 1.55 |
| volatility | low | 106 | -5.90 | -1.44 | 0.71 |
| volatility | mid | 60 | -13.13 | -1.93 | 0.53 |
| trend_20d | down | 30 | 8.08 | 0.55 | 1.30 |
| trend_20d | range | 137 | -6.48 | -1.40 | 0.74 |
| trend_20d | up | 51 | -2.01 | -0.36 | 0.88 |
| session | ny | 218 | -3.43 | -0.91 | 0.85 |
| weekday | Friday | 48 | 7.43 | 0.80 | 1.37 |
| weekday | Monday | 39 | 4.27 | 0.49 | 1.27 |
| weekday | Thursday | 45 | -10.24 | -1.20 | 0.64 |
| weekday | Tuesday | 41 | -15.40 | -2.29 | 0.42 |
| weekday | Wednesday | 45 | -3.99 | -0.49 | 0.83 |
| year | 2022 | 98 | 2.40 | 0.34 | 1.09 |
| year | 2023 | 120 | -8.20 | -2.22 | 0.61 |
| direction | long | 119 | -7.72 | -1.65 | 0.67 |
| direction | short | 99 | 1.72 | 0.28 | 1.08 |

## Walk-forward folds
| fold | train | test | action | pick | train t | val $/trade | test trades | test net |
|---|---|---|---|---|---|---|---|---|
| 0 | 2019-05-07..2021-04-16 | 2021-10-12..2022-04-06 | stand aside (failed validation) | `{"ref": "prev_close", "entry": "15:45", "thr": 0.25, "exit": "15:59"}` | 2.49 | -10.47 |  | n/a |
| 1 | 2019-10-30..2021-10-11 | 2022-04-07..2022-09-30 | traded | `{"ref": "open", "entry": "15:45", "thr": 0.25, "exit": "15:59"}` | 2.02 | 21.43 | 98 | 234.90 |
| 2 | 2020-04-28..2022-04-06 | 2022-10-03..2023-03-29 | stand aside (failed validation) | `{"ref": "open", "entry": "15:45", "thr": 0.5, "exit": "15:59"}` | 2.21 | -4.79 |  | n/a |
| 3 | 2020-10-21..2022-09-30 | 2023-03-30..2023-09-21 | traded | `{"ref": "open", "entry": "15:45", "thr": 0.0, "exit": "15:59"}` | 1.79 | 1.65 | 120 | -983.50 |
| 4 | 2021-04-19..2023-03-29 | 2023-09-22..2024-03-19 | stand aside (failed validation) | `{"ref": "open", "entry": "15:45", "thr": 0.0, "exit": "15:59"}` | 1.99 | -8.20 |  | n/a |
| 5 | 2021-10-12..2023-09-21 | 2024-03-20..2024-09-12 | stand aside (failed validation) | `{"ref": "open", "entry": "15:30", "thr": 0.25, "exit": "15:59"}` | 1.62 | -10.42 |  | n/a |
| 6 | 2022-04-07..2024-03-19 | 2024-09-13..2025-03-11 | stand aside (failed validation) | `{"ref": "prev_close", "entry": "15:30", "thr": 0.0, "exit": "15:59"}` | -0.62 | -2.57 |  | n/a |
| 7 | 2022-10-03..2024-09-12 | 2025-03-12..2025-08-28 | stand aside (failed validation) | `{"ref": "open", "entry": "15:45", "thr": 0.25, "exit": "16:10"}` | -0.23 | -24.19 |  | n/a |

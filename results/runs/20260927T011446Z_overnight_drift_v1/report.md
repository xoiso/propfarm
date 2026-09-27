# overnight_drift@v1: **FAIL**

_Run 20260927T011446Z_overnight_drift_v1 | code 9469e841b1fef3f5 | data f7ee1ce394c25af2 | research ['2019-05-07', '2025-08-28'] | vault from 2025-09-01_

## Hypothesis
Overnight drift after end-of-day selling (Boyarchenko, Larsen & Whelan 2023, 'The Overnight Drift', RFS). Hypothesis: dealers who absorb end-of-day selling pressure demand compensation, so US index futures earn much of their return overnight, concentrated around the European open (~02:00-03:00 ET), and more so after the cash session closed weak. Long only (a risk premium, not a directional forecast). Conditions: (prior cash session closed weak, `cond`) + (overnight time window). No unconditional variant in the grid: the claim under test is that the weak-close condition adds to a plain time-of-day premium (the ablation measures the unconditional version). cond: down_close = prior 09:30->16:00 return < 0 | down_last_hour = prior 15:00->16:00 return < 0 | down_big = prior 09:30->16:00 return < -0.5 sigma. Rules: buy at `entry` (market), exit at `exit` (before the cash open). Catastrophe stop `stop` x sigma_pts below the entry price.

## Why it FAILED
- stitched test expectancy $-1.76/trade is not positive after costs
- stitched test t-stat -0.18 < 1.0
- loses money at 1.5x costs ($-3.12/trade)
- null test 'day_shuffle': beats only 46% of random alternatives
- null test 'random_direction': beats only 46% of random alternatives
- null test 'time_shift': beats only 18% of random alternatives
- prop hard constraint lucid_pro_50k: max loss hit intraday in eval #1 on 2025-04-04 (after 0 passed eval(s))
- prop hard constraint lucid_pro_50k_owner: max loss hit intraday in eval #1 on 2025-04-04 (after 0 passed eval(s))

## Stitched walk-forward TEST (the only evidence that counts)
- trades 231 | win rate 53% | expectancy $-1.76 | t -0.18 | PF 0.96
- gross $219.50 | costs $626.20 | NET $-406.70
- cost stress x1.5: $-3.12/trade
- folds: 8 total, 4 traded, 50% of traded profitable

## Prop-firm hard constraints (consecutive evals over the whole test; any breach = FAIL)
- lucid_pro_50k: BREACHED max loss hit intraday in eval #1 on 2025-04-04 | evals passed 0 of 1 started
- lucid_pro_50k_owner: BREACHED max loss hit intraday in eval #1 on 2025-04-04 | evals passed 0 of 1 started

## Null tests (share of random alternatives beaten)
- day_shuffle: 46%
- random_direction: 46%
- time_shift: 18%

## Robustness and multiple testing
- one-step parameter perturbations profitable in test: 50%
- deflated Sharpe vs 8 family evaluations ever run: 0.05
- PBO over the full grid (research period): 0.23
- ledger before this run: 1348 trials, 7 family evaluations

## Ablations (component removed -> test expectancy)
- without weak_close_condition: $1.18/trade (482 trades, 4 folds) vs $-1.76 with it

## Regimes (stitched test)
| dimension | regime | trades | $/trade | t | PF |
|---|---|---|---|---|---|
| volatility | high | 74 | -20.81 | -0.91 | 0.68 |
| volatility | low | 85 | -2.26 | -0.18 | 0.95 |
| volatility | mid | 72 | 18.42 | 1.24 | 1.57 |
| trend_20d | down | 30 | -44.67 | -1.17 | 0.50 |
| trend_20d | range | 151 | -11.83 | -1.34 | 0.74 |
| trend_20d | up | 50 | 54.38 | 1.98 | 3.23 |
| session | asia | 231 | -1.76 | -0.18 | 0.96 |
| weekday | Friday | 28 | -22.65 | -1.34 | 0.48 |
| weekday | Monday | 37 | -10.81 | -0.46 | 0.76 |
| weekday | Sunday | 23 | 50.04 | 0.91 | 1.94 |
| weekday | Thursday | 51 | -10.38 | -0.55 | 0.80 |
| weekday | Tuesday | 48 | -15.04 | -0.74 | 0.69 |
| weekday | Wednesday | 44 | 16.54 | 0.85 | 1.47 |
| year | 2022 | 36 | -11.77 | -0.78 | 0.69 |
| year | 2023 | 51 | 7.41 | 0.75 | 1.29 |
| year | 2024 | 86 | -12.87 | -1.16 | 0.66 |
| year | 2025 | 58 | 12.86 | 0.39 | 1.16 |
| direction | long | 231 | -1.76 | -0.18 | 0.96 |

## Walk-forward folds
| fold | train | test | action | pick | train t | val $/trade | test trades | test net |
|---|---|---|---|---|---|---|---|---|
| 0 | 2019-05-07..2021-04-16 | 2021-10-12..2022-04-06 | stand aside (failed validation) | `{"entry": "18:05", "exit": "03:30", "cond": "down_last_hour", "stop": 3.0}` | 2.45 | -19.93 |  | n/a |
| 1 | 2019-10-30..2021-10-11 | 2022-04-07..2022-09-30 | stand aside (failed validation) | `{"entry": "18:05", "exit": "09:25", "cond": "down_last_hour", "stop": 1.0}` | 1.73 | -23.40 |  | n/a |
| 2 | 2020-04-28..2022-04-06 | 2022-10-03..2023-03-29 | traded | `{"entry": "01:00", "exit": "03:30", "cond": "down_close", "stop": 3.0}` | 1.93 | 13.61 | 60 | -335.50 |
| 3 | 2020-10-21..2022-09-30 | 2023-03-30..2023-09-21 | stand aside (failed validation) | `{"entry": "21:00", "exit": "03:30", "cond": "down_close", "stop": 1.0}` | 2.49 | -12.04 |  | n/a |
| 4 | 2021-04-19..2023-03-29 | 2023-09-22..2024-03-19 | traded | `{"entry": "21:00", "exit": "03:30", "cond": "down_close", "stop": 1.0}` | 1.25 | 8.12 | 57 | 605.10 |
| 5 | 2021-10-12..2023-09-21 | 2024-03-20..2024-09-12 | traded | `{"entry": "01:00", "exit": "03:30", "cond": "down_close", "stop": 1.0}` | 1.70 | 4.70 | 56 | -1,422.20 |
| 6 | 2022-04-07..2024-03-19 | 2024-09-13..2025-03-11 | stand aside (failed validation) | `{"entry": "18:05", "exit": "03:30", "cond": "down_close", "stop": 3.0}` | 1.73 | -10.69 |  | n/a |
| 7 | 2022-10-03..2024-09-12 | 2025-03-12..2025-08-28 | traded | `{"entry": "18:05", "exit": "03:30", "cond": "down_last_hour", "stop": 1.0}` | 2.83 | 14.41 | 58 | 745.90 |

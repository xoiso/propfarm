# turn_of_month@v1: **FAIL**

_Run 20260927T011505Z_turn_of_month_v1 | code 9469e841b1fef3f5 | data f7ee1ce394c25af2 | research ['2019-05-07', '2025-08-28'] | vault from 2025-09-01_

## Hypothesis
Turn-of-the-month effect (Lakonishok & Smidt 1988; McConnell & Xu 2008, 'Equity returns at the turn of the month'). Hypothesis: month-end / month-start cash flows (payroll, pension and fund contributions, rebalancing) are invested at the turn of the month, so index returns concentrate from the last trading day of a month through the first few days of the next. Long only. Window days are counted on a Mon-Fri business-day calendar (known in advance); in the few months where the last/first business day is an exchange holiday or half-day, that slot trades what the session offers (or nothing) rather than shifting to the nearest full session. Rules: on each window day buy at the session start and exit at its end - session: full = 18:05 prior evening -> 16:40 | night = 18:05 -> 09:25 | rth = 09:31 -> 15:59. Catastrophe stop `stop` x sigma_pts.

## Why it FAILED
- stitched test t-stat 0.30 < 1.0
- null test 'day_shuffle': beats only 57% of random alternatives
- null test 'random_direction': beats only 74% of random alternatives
- null test 'time_shift': beats only 60% of random alternatives
- prop hard constraint lucid_pro_50k: max loss hit intraday in eval #1 on 2024-01-31 (after 0 passed eval(s))
- prop hard constraint lucid_pro_50k_owner: max loss hit intraday in eval #1 on 2024-01-30 (after 0 passed eval(s))

## Stitched walk-forward TEST (the only evidence that counts)
- trades 127 | win rate 54% | expectancy $8.72 | t 0.30 | PF 1.07
- gross $1,430.50 | costs $323.40 | NET $1,107.10
- cost stress x1.5: $7.44/trade
- folds: 8 total, 5 traded, 60% of traded profitable

## Prop-firm hard constraints (consecutive evals over the whole test; any breach = FAIL)
- lucid_pro_50k: BREACHED max loss hit intraday in eval #1 on 2024-01-31 | evals passed 0 of 1 started
- lucid_pro_50k_owner: BREACHED max loss hit intraday in eval #1 on 2024-01-30 | evals passed 0 of 1 started

## Null tests (share of random alternatives beaten)
- day_shuffle: 57%
- random_direction: 74%
- time_shift: 60%

## Robustness and multiple testing
- one-step parameter perturbations profitable in test: 60%
- deflated Sharpe vs 9 family evaluations ever run: 0.11
- PBO over the full grid (research period): 0.81
- ledger before this run: 1406 trials, 8 family evaluations

## Ablations (component removed -> test expectancy)
- without month_turn_window: $18.95/trade (624 trades, 5 folds) vs $8.72 with it

## Regimes (stitched test)
| dimension | regime | trades | $/trade | t | PF |
|---|---|---|---|---|---|
| volatility | high | 36 | -45.58 | -0.72 | 0.74 |
| volatility | low | 61 | -14.09 | -0.45 | 0.86 |
| volatility | mid | 30 | 120.25 | 1.73 | 2.08 |
| trend_20d | down | 8 | 91.55 | 0.52 | 1.62 |
| trend_20d | range | 79 | 10.80 | 0.30 | 1.09 |
| trend_20d | up | 40 | -11.97 | -0.25 | 0.90 |
| session | asia | 69 | 0.25 | 0.01 | 1.00 |
| session | ny | 58 | 18.79 | 0.40 | 1.14 |
| weekday | Friday | 11 | 48.39 | 0.45 | 1.41 |
| weekday | Monday | 26 | -24.80 | -0.36 | 0.82 |
| weekday | Sunday | 14 | -34.81 | -0.47 | 0.68 |
| weekday | Thursday | 26 | -28.07 | -0.48 | 0.78 |
| weekday | Tuesday | 25 | -48.26 | -0.62 | 0.74 |
| weekday | Wednesday | 25 | 145.73 | 2.86 | 3.81 |
| year | 2023 | 47 | 38.86 | 1.24 | 1.66 |
| year | 2024 | 58 | -15.44 | -0.34 | 0.90 |
| year | 2025 | 22 | 8.00 | 0.08 | 1.04 |
| direction | long | 127 | 8.72 | 0.30 | 1.07 |

## Walk-forward folds
| fold | train | test | action | pick | train t | val $/trade | test trades | test net |
|---|---|---|---|---|---|---|---|---|
| 0 | 2019-05-07..2021-04-16 | 2021-10-12..2022-04-06 | stand aside (failed validation) | `{"window": "-2,+3", "session": "full", "stop": 1.0}` | 2.15 | -52.84 |  | n/a |
| 1 | 2019-10-30..2021-10-11 | 2022-04-07..2022-09-30 | stand aside (failed validation) | `{"window": "-2,+3", "session": "full", "stop": 2.0}` | 1.92 | -3.68 |  | n/a |
| 2 | 2020-04-28..2022-04-06 | 2022-10-03..2023-03-29 | stand aside (failed validation) | `{"window": "-1,+1", "session": "night", "stop": 2.0}` | 2.28 | -61.11 |  | n/a |
| 3 | 2020-10-21..2022-09-30 | 2023-03-30..2023-09-21 | traded | `{"window": "-2,+3", "session": "night", "stop": 2.0}` | 1.44 | 2.56 | 30 | 650.00 |
| 4 | 2021-04-19..2023-03-29 | 2023-09-22..2024-03-19 | traded | `{"window": "-2,+3", "session": "full", "stop": 2.0}` | 0.47 | 58.40 | 29 | -65.80 |
| 5 | 2021-10-12..2023-09-21 | 2024-03-20..2024-09-12 | traded | `{"window": "-2,+3", "session": "rth", "stop": 1.0}` | 1.07 | 21.70 | 29 | 148.20 |
| 6 | 2022-04-07..2024-03-19 | 2024-09-13..2025-03-11 | traded | `{"window": "-2,+3", "session": "rth", "stop": 1.0}` | 1.78 | 5.11 | 29 | 941.70 |
| 7 | 2022-10-03..2024-09-12 | 2025-03-12..2025-08-28 | traded | `{"window": "-1,+1", "session": "full", "stop": 1.0}` | 1.55 | 55.60 | 10 | -567.00 |

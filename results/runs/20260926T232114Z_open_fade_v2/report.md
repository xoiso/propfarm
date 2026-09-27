# open_fade@v2: **FAIL**

_Run 20260926T232114Z_open_fade_v2 | code f5b391aa186888b9 | data f7ee1ce394c25af2 | research ['2019-05-07', '2025-08-28'] | vault from 2025-09-01_

## Hypothesis
Overnight-gap fade at the NY open. Hypothesis: large overnight moves happen on thin liquidity; when the cash session opens and full liquidity arrives, part of an outsized gap tends to retrace. Conditions: (gap size beyond a volatility-scaled threshold) + (time-of-day: entry after the first minutes of the open) + (volatility regime filter). Rules: gap = open(09:30) - prior cash close, in sigma_pts. If |gap| >= g, fade it at 09:30+delay (market). Target: `fill` fraction of the gap back toward prior close. Stop: stop_sig x sigma_pts. Exit at `exit`.

## Why it FAILED
- stitched test expectancy $-40.85/trade is not positive after costs
- stitched test t-stat -2.85 < 1.0
- loses money at 1.5x costs ($-42.09/trade)
- null test 'day_shuffle': beats only 0% of random alternatives
- null test 'random_direction': beats only 0% of random alternatives
- null test 'time_shift': beats only 0% of random alternatives
- parameter spike: only 8% of one-step perturbations profitable in test
- only 0% of traded walk-forward folds profitable
- prop hard constraint lucid_pro_50k: max loss hit intraday in eval #1 on 2022-09-27 (after 0 passed eval(s))
- prop hard constraint lucid_pro_50k_owner: max loss hit intraday in eval #1 on 2022-09-27 (after 0 passed eval(s))
- catastrophic regime volatility=mid: 41 trades, t -2.40
- catastrophic regime trend_20d=range: 89 trades, t -2.98
- catastrophic regime session=ny: 130 trades, t -2.85
- catastrophic regime direction=long: 61 trades, t -3.18

## Stitched walk-forward TEST (the only evidence that counts)
- trades 130 | win rate 31% | expectancy $-40.85 | t -2.85 | PF 0.57
- gross $-4,989.50 | costs $321.50 | NET $-5,311.00
- cost stress x1.5: $-42.09/trade
- folds: 7 total, 4 traded, 0% of traded profitable

## Prop-firm hard constraints (consecutive evals over the whole test; any breach = FAIL)
- lucid_pro_50k: BREACHED max loss hit intraday in eval #1 on 2022-09-27 | evals passed 0 of 1 started
- lucid_pro_50k_owner: BREACHED max loss hit intraday in eval #1 on 2022-09-27 | evals passed 0 of 1 started

## Null tests (share of random alternatives beaten)
- day_shuffle: 0%
- random_direction: 0%
- time_shift: 0%

## Robustness and multiple testing
- one-step parameter perturbations profitable in test: 8%
- deflated Sharpe vs 5 family evaluations ever run: 0.00
- PBO over the full grid (research period): 0.19
- ledger before this run: 1080 trials, 4 family evaluations

## Ablations (component removed -> test expectancy)
- without vol_filter: $-9.45/trade (47 trades, 1 folds) vs $-40.85 with it
- without gap_filter: $-8.71/trade (430 trades, 4 folds) vs $-40.85 with it
- without open_delay: $31.56/trade (73 trades, 2 folds) vs $-40.85 with it

## Regimes (stitched test)
| dimension | regime | trades | $/trade | t | PF |
|---|---|---|---|---|---|
| volatility | high | 43 | -45.67 | -1.44 | 0.61 |
| volatility | low | 46 | -26.94 | -1.34 | 0.64 |
| volatility | mid | 41 | -51.41 | -2.40 | 0.45 |
| trend_20d | down | 16 | -26.32 | -0.55 | 0.75 |
| trend_20d | range | 89 | -52.28 | -2.98 | 0.48 |
| trend_20d | up | 25 | -9.48 | -0.35 | 0.86 |
| session | ny | 130 | -40.85 | -2.85 | 0.57 |
| weekday | Friday | 28 | -67.89 | -2.16 | 0.41 |
| weekday | Monday | 26 | 1.68 | 0.05 | 1.02 |
| weekday | Thursday | 30 | -27.11 | -0.85 | 0.70 |
| weekday | Tuesday | 20 | -45.64 | -1.23 | 0.55 |
| weekday | Wednesday | 26 | -66.46 | -2.67 | 0.30 |
| year | 2022 | 37 | -51.63 | -1.98 | 0.50 |
| year | 2023 | 10 | -38.05 | -1.45 | 0.35 |
| year | 2024 | 60 | -20.85 | -0.88 | 0.77 |
| year | 2025 | 23 | -76.91 | -2.59 | 0.31 |
| direction | long | 61 | -64.58 | -3.18 | 0.41 |
| direction | short | 69 | -19.88 | -1.00 | 0.76 |

## Walk-forward folds
| fold | train | test | action | pick | train t | val $/trade | test trades | test net |
|---|---|---|---|---|---|---|---|---|
| 0 | 2019-05-07..2021-04-16 | 2021-10-12..2022-04-06 | stand aside (failed validation) | `{"g": 1.0, "delay": 15, "fill": 1.0, "stop_sig": 0.6, "exit": "11:00", "vol": "none"}` | 1.40 | -73.99 |  | n/a |
| 1 | 2019-10-30..2021-10-11 | 2022-04-07..2022-09-30 | traded | `{"g": 0.5, "delay": 0, "fill": 0.5, "stop_sig": 0.3, "exit": "11:00", "vol": "none"}` | 1.54 | 0.59 | 37 | -1,910.40 |
| 2 | 2020-04-28..2022-04-06 | 2022-10-03..2023-03-29 | stand aside (failed validation) | `{"g": 1.0, "delay": 0, "fill": 1.0, "stop_sig": 0.3, "exit": "11:00", "vol": "none"}` | 0.97 | 19.98 |  | n/a |
| 3 | 2020-10-21..2022-09-30 | 2023-03-30..2023-09-21 | traded | `{"g": 1.0, "delay": 0, "fill": 1.0, "stop_sig": 0.3, "exit": "11:00", "vol": "none"}` | 0.15 | 86.86 | 10 | -380.50 |
| 4 | 2021-04-19..2023-03-29 | 2023-09-22..2024-03-19 | stand aside (failed validation) | `{"g": 1.0, "delay": 0, "fill": 1.0, "stop_sig": 0.3, "exit": "13:00", "vol": "none"}` | 1.81 | -50.05 |  | n/a |
| 5 | 2021-10-12..2023-09-21 | 2024-03-20..2024-09-12 | traded | `{"g": 0.5, "delay": 30, "fill": 1.0, "stop_sig": 0.6, "exit": "13:00", "vol": "skip_high"}` | 1.26 | 0.06 | 29 | -874.05 |
| 6 | 2022-04-07..2024-03-19 | 2024-09-13..2025-03-11 | traded | `{"g": 0.5, "delay": 30, "fill": 1.0, "stop_sig": 0.3, "exit": "13:00", "vol": "none"}` | 1.08 | 3.39 | 54 | -2,146.05 |

## Correction 2026-09-26 (time_shift placebo bug)
The original time_shift placebo leaked the future (moved entries earlier). Re-measured on the same test trades with forward-only shifts: time_shift 0% -> 0%. Verdict under the frozen rules: **FAIL** (was FAIL).
- stitched test expectancy $-40.85/trade is not positive after costs
- stitched test t-stat -2.85 < 1.0
- loses money at 1.5x costs ($-42.09/trade)
- null test 'day_shuffle': beats only 0% of random alternatives
- null test 'random_direction': beats only 0% of random alternatives
- null test 'time_shift': beats only 0% of random alternatives
- parameter spike: only 8% of one-step perturbations profitable in test
- only 0% of traded walk-forward folds profitable
- prop hard constraint lucid_pro_50k: max loss hit intraday in eval #1 on 2022-09-27 (after 0 passed eval(s))
- prop hard constraint lucid_pro_50k_owner: max loss hit intraday in eval #1 on 2022-09-27 (after 0 passed eval(s))
- catastrophic regime volatility=mid: 41 trades, t -2.40
- catastrophic regime trend_20d=range: 89 trades, t -2.98
- catastrophic regime session=ny: 130 trades, t -2.85
- catastrophic regime direction=long: 61 trades, t -3.18

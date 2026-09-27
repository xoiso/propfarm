# noise_area@v1: **FAIL**

_Run 20260927T011542Z_noise_area_v1 | code 9469e841b1fef3f5 | data f7ee1ce394c25af2 | research ['2019-05-07', '2025-08-28'] | vault from 2025-09-01_

## Hypothesis
Intraday momentum beyond the 'noise area' (Zarattini, Aziz & Barbon 2024, 'Beat the Market: An Effective Intraday Momentum Strategy for S&P500 ETF (SPY)'). Hypothesis: ordinary intraday wandering has a typical size for each time of day; a move beyond it signals an order-flow imbalance that tends to persist into the close. Rules: s(t) = mean over the prior `lookback` FULL cash sessions (a 16:00 bar exists; holiday half-days are skipped) of |price(t) / open(09:30) - 1| at the same time of day. Upper band = max(open, prior close) x (1 + mult x s(t)); lower = min(open, prior close) x (1 - mult x s(t)). At each checkpoint (every `check` min from 10:00 to 15:30), if price is above the upper band go long, below the lower band go short (market). Stop: open = back through the day's reference (max/min of open and prior close) | half = halfway back to it. Exit 15:55. SIMPLIFIED vs the paper: a fixed stop instead of the paper's checkpoint exit at max(band, VWAP), and no volatility sizing.

## Why it FAILED
- prop hard constraint lucid_pro_50k: max loss hit intraday in eval #3 on 2025-06-23 (after 2 passed eval(s))
- prop hard constraint lucid_pro_50k_owner: max loss hit intraday in eval #3 on 2025-06-23 (after 2 passed eval(s))

## Stitched walk-forward TEST (the only evidence that counts)
- trades 378 | win rate 43% | expectancy $13.54 | t 1.43 | PF 1.21
- gross $6,038.50 | costs $920.60 | NET $5,117.90
- cost stress x1.5: $12.32/trade
- folds: 8 total, 6 traded, 67% of traded profitable

## Prop-firm hard constraints (consecutive evals over the whole test; any breach = FAIL)
- lucid_pro_50k: BREACHED max loss hit intraday in eval #3 on 2025-06-23 | evals passed 2 of 3 started | median days to pass 436
- lucid_pro_50k_owner: BREACHED max loss hit intraday in eval #3 on 2025-06-23 | evals passed 2 of 3 started | median days to pass 436

## Null tests (share of random alternatives beaten)
- day_shuffle: 96%
- random_direction: 96%
- time_shift: 99%

## Robustness and multiple testing
- one-step parameter perturbations profitable in test: 74%
- deflated Sharpe vs 11 family evaluations ever run: 0.44
- PBO over the full grid (research period): 0.57
- ledger before this run: 1452 trials, 10 family evaluations

## Ablations (component removed -> test expectancy)
- without vol_filter: $28.36/trade (135 trades, 2 folds) vs $13.54 with it
- without noise_band: $1.07/trade (2279 trades, 6 folds) vs $13.54 with it

## Regimes (stitched test)
| dimension | regime | trades | $/trade | t | PF |
|---|---|---|---|---|---|
| volatility | high | 111 | 26.09 | 1.21 | 1.33 |
| volatility | low | 164 | 11.76 | 0.94 | 1.22 |
| volatility | mid | 103 | 2.84 | 0.17 | 1.04 |
| trend_20d | down | 37 | -27.06 | -0.79 | 0.73 |
| trend_20d | range | 246 | 29.53 | 2.43 | 1.49 |
| trend_20d | up | 95 | -12.05 | -0.79 | 0.81 |
| session | ny | 378 | 13.54 | 1.43 | 1.21 |
| weekday | Friday | 88 | 22.00 | 1.08 | 1.33 |
| weekday | Monday | 64 | 10.11 | 0.43 | 1.16 |
| weekday | Thursday | 82 | 12.15 | 0.55 | 1.17 |
| weekday | Tuesday | 77 | 15.72 | 0.89 | 1.28 |
| weekday | Wednesday | 67 | 4.90 | 0.22 | 1.07 |
| year | 2021 | 44 | 15.31 | 0.67 | 1.34 |
| year | 2022 | 90 | 25.55 | 1.12 | 1.34 |
| year | 2023 | 117 | 8.40 | 0.63 | 1.16 |
| year | 2024 | 59 | 21.05 | 0.84 | 1.33 |
| year | 2025 | 68 | -1.17 | -0.05 | 0.99 |
| direction | long | 195 | 20.95 | 1.87 | 1.41 |
| direction | short | 183 | 5.65 | 0.36 | 1.07 |

## Walk-forward folds
| fold | train | test | action | pick | train t | val $/trade | test trades | test net |
|---|---|---|---|---|---|---|---|---|
| 0 | 2019-05-07..2021-04-16 | 2021-10-12..2022-04-06 | traded | `{"lookback": 14, "mult": 1.0, "check": 30, "stop": "half", "vol": "none"}` | 2.13 | 16.83 | 109 | 2,201.70 |
| 1 | 2019-10-30..2021-10-11 | 2022-04-07..2022-09-30 | stand aside (failed validation) | `{"lookback": 20, "mult": 1.5, "check": 30, "stop": "open", "vol": "skip_high"}` | 2.98 | -53.78 |  | n/a |
| 2 | 2020-04-28..2022-04-06 | 2022-10-03..2023-03-29 | traded | `{"lookback": 10, "mult": 1.5, "check": 30, "stop": "half", "vol": "none"}` | 3.09 | 61.92 | 60 | 35.50 |
| 3 | 2020-10-21..2022-09-30 | 2023-03-30..2023-09-21 | traded | `{"lookback": 20, "mult": 1.5, "check": 30, "stop": "half", "vol": "none"}` | 3.59 | 20.28 | 45 | 2,609.00 |
| 4 | 2021-04-19..2023-03-29 | 2023-09-22..2024-03-19 | traded | `{"lookback": 20, "mult": 1.5, "check": 30, "stop": "half", "vol": "none"}` | 3.29 | 57.98 | 68 | -565.10 |
| 5 | 2021-10-12..2023-09-21 | 2024-03-20..2024-09-12 | stand aside (failed validation) | `{"lookback": 20, "mult": 1.5, "check": 30, "stop": "half", "vol": "none"}` | 3.57 | -8.31 |  | n/a |
| 6 | 2022-04-07..2024-03-19 | 2024-09-13..2025-03-11 | traded | `{"lookback": 20, "mult": 1.5, "check": 30, "stop": "open", "vol": "skip_high"}` | 3.26 | 45.66 | 44 | 2,511.20 |
| 7 | 2022-10-03..2024-09-12 | 2025-03-12..2025-08-28 | traded | `{"lookback": 20, "mult": 1.0, "check": 30, "stop": "half", "vol": "skip_high"}` | 2.75 | 21.12 | 52 | -1,674.40 |

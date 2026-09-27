# vwap_reversion@v1: **FAIL**

_Run 20260927T011606Z_vwap_reversion_v1 | code 9469e841b1fef3f5 | data f7ee1ce394c25af2 | research ['2019-05-07', '2025-08-28'] | vault from 2025-09-01_

## Hypothesis
Midday mean reversion to the session VWAP. Hypothesis: away from the open and the close, large deviations from the volume-weighted average price are mostly liquidity-driven (inventory, stop runs) and partly revert as liquidity providers step in. Counter-view: NQ trends intraday - this family tests whether midday reversion exists at all. Rules: VWAP from 09:30 over bars CLOSED by each 5-minute checkpoint in `window`; dev = (price - VWAP) / sigma_pts. If |dev| >= z, fade toward VWAP (market). Target: vwap = the VWAP level at entry | half = halfway to it. Stop: stop_mult x |price - VWAP| beyond the entry. Exit 15:55.

## Why it FAILED
- stitched test expectancy $-16.22/trade is not positive after costs
- stitched test t-stat -1.11 < 1.0
- loses money at 1.5x costs ($-17.34/trade)
- null test 'day_shuffle': beats only 2% of random alternatives
- null test 'random_direction': beats only 20% of random alternatives
- null test 'time_shift': beats only 18% of random alternatives
- parameter spike: only 25% of one-step perturbations profitable in test
- only 0% of traded walk-forward folds profitable
- prop hard constraint lucid_pro_50k: max loss hit intraday in eval #1 on 2022-01-13 (after 0 passed eval(s))
- prop hard constraint lucid_pro_50k_owner: max loss hit intraday in eval #1 on 2022-01-13 (after 0 passed eval(s))

## Stitched walk-forward TEST (the only evidence that counts)
- trades 269 | win rate 54% | expectancy $-16.22 | t -1.11 | PF 0.83
- gross $-3,760.50 | costs $601.80 | NET $-4,362.30
- cost stress x1.5: $-17.34/trade
- folds: 8 total, 2 traded, 0% of traded profitable

## Prop-firm hard constraints (consecutive evals over the whole test; any breach = FAIL)
- lucid_pro_50k: BREACHED max loss hit intraday in eval #1 on 2022-01-13 | evals passed 0 of 1 started
- lucid_pro_50k_owner: BREACHED max loss hit intraday in eval #1 on 2022-01-13 | evals passed 0 of 1 started

## Null tests (share of random alternatives beaten)
- day_shuffle: 2%
- random_direction: 20%
- time_shift: 18%

## Robustness and multiple testing
- one-step parameter perturbations profitable in test: 25%
- deflated Sharpe vs 12 family evaluations ever run: 0.00
- PBO over the full grid (research period): 0.47
- ledger before this run: 1505 trials, 11 family evaluations

## Ablations (component removed -> test expectancy)
- vol_filter: not used by the selected variants (nothing to remove)

## Regimes (stitched test)
| dimension | regime | trades | $/trade | t | PF |
|---|---|---|---|---|---|
| volatility | high | 141 | -34.07 | -1.34 | 0.73 |
| volatility | low | 87 | 8.39 | 0.62 | 1.17 |
| volatility | mid | 41 | -7.03 | -0.27 | 0.90 |
| trend_20d | down | 58 | -52.69 | -1.01 | 0.69 |
| trend_20d | range | 131 | -18.20 | -1.09 | 0.79 |
| trend_20d | up | 80 | 13.47 | 0.88 | 1.27 |
| session | ny | 269 | -16.22 | -1.11 | 0.83 |
| weekday | Friday | 60 | 4.25 | 0.18 | 1.06 |
| weekday | Monday | 49 | 23.28 | 0.80 | 1.34 |
| weekday | Thursday | 48 | -14.36 | -0.41 | 0.86 |
| weekday | Tuesday | 54 | -32.23 | -1.13 | 0.64 |
| weekday | Wednesday | 58 | -57.38 | -1.34 | 0.56 |
| year | 2021 | 68 | -22.78 | -1.55 | 0.64 |
| year | 2022 | 88 | -13.95 | -0.72 | 0.84 |
| year | 2025 | 113 | -14.03 | -0.47 | 0.88 |
| direction | long | 153 | -6.97 | -0.38 | 0.93 |
| direction | short | 116 | -28.41 | -1.20 | 0.69 |

## Walk-forward folds
| fold | train | test | action | pick | train t | val $/trade | test trades | test net |
|---|---|---|---|---|---|---|---|---|
| 0 | 2019-05-07..2021-04-16 | 2021-10-12..2022-04-06 | traded | `{"z": 0.4, "stop_mult": 1.0, "target": "half", "window": "11:00-14:30", "vol": "none"}` | 0.81 | 3.92 | 156 | -2,777.20 |
| 1 | 2019-10-30..2021-10-11 | 2022-04-07..2022-09-30 | stand aside (failed validation) | `{"z": 0.6, "stop_mult": 1.0, "target": "half", "window": "11:00-14:30", "vol": "none"}` | 1.62 | -30.28 |  | n/a |
| 2 | 2020-04-28..2022-04-06 | 2022-10-03..2023-03-29 | stand aside (failed validation) | `{"z": 0.6, "stop_mult": 0.5, "target": "half", "window": "11:00-14:30", "vol": "skip_high"}` | 0.39 | -63.75 |  | n/a |
| 3 | 2020-10-21..2022-09-30 | 2023-03-30..2023-09-21 | stand aside (failed validation) | `{"z": 0.6, "stop_mult": 0.5, "target": "half", "window": "10:30-15:00", "vol": "skip_high"}` | -0.75 | -30.27 |  | n/a |
| 4 | 2021-04-19..2023-03-29 | 2023-09-22..2024-03-19 | stand aside (failed validation) | `{"z": 0.6, "stop_mult": 1.0, "target": "half", "window": "10:30-15:00", "vol": "skip_high"}` | -1.43 | -24.79 |  | n/a |
| 5 | 2021-10-12..2023-09-21 | 2024-03-20..2024-09-12 | stand aside (failed validation) | `{"z": 0.6, "stop_mult": 1.0, "target": "vwap", "window": "11:00-14:30", "vol": "skip_high"}` | -1.79 | -13.31 |  | n/a |
| 6 | 2022-04-07..2024-03-19 | 2024-09-13..2025-03-11 | stand aside (failed validation) | `{"z": 0.25, "stop_mult": 1.0, "target": "vwap", "window": "11:00-14:30", "vol": "none"}` | -1.19 | -19.72 |  | n/a |
| 7 | 2022-10-03..2024-09-12 | 2025-03-12..2025-08-28 | traded | `{"z": 0.4, "stop_mult": 1.0, "target": "vwap", "window": "10:30-15:00", "vol": "none"}` | -1.44 | 2.90 | 113 | -1,585.10 |

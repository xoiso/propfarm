# noise_area_x@v1: **FAIL**

_Run 20260928T060221Z_noise_area_x_v1 | code c474850a1c5a01d0 | data 90aa78d913f0a729 | research ['2017-07-11', '2025-08-28'] | vault from 2025-09-01_

## Hypothesis
REPLICATION (batch 6, frozen 2026-09-27 before any ES or RTY data existed here) of noise_area@v1 on other equity-index futures - identical rule code, grid and ablations; nothing re-tuned. A real effect should appear beyond NQ; one that lives only in NQ is likely noise. Candidate rule fixed now: PASS under kill criteria v5 on one market AND positive stitched-test net expectancy on the other. Tick note: rules round prices to 0.25 (the NQ/ES tick); RTY ticks 0.10, so RTY levels sit on a 0.25 grid (<= 0.15 pt off). Original hypothesis: Intraday momentum beyond the 'noise area' (Zarattini, Aziz & Barbon 2024, 'Beat the Market: An Effective Intraday Momentum Strategy for S&P500 ETF (SPY)'). Hypothesis: ordinary intraday wandering has a typical size for each time of day; a move beyond it signals an order-flow imbalance that tends to persist into the close. Rules: s(t) = mean over the prior `lookback` FULL cash sessions (a 16:00 bar exists; holiday half-days are skipped) of |price(t) / open(09:30) - 1| at the same time of day. Upper band = max(open, prior close) x (1 + mult x s(t)); lower = min(open, prior close) x (1 - mult x s(t)). At each checkpoint (every `check` min from 10:00 to 15:30), if price is above the upper band go long, below the lower band go short (market). Stop: open = back through the day's reference (max/min of open and prior close) | half = halfway back to it. Exit 15:55. SIMPLIFIED vs the paper: a fixed stop instead of the paper's checkpoint exit at max(band, VWAP), and no volatility sizing.

## Why it FAILED
- stitched test t-stat 0.43 < 1.0
- null test 'day_shuffle': beats only 86% of random alternatives
- null test 'random_direction': beats only 88% of random alternatives

## Stitched walk-forward TEST (the only evidence that counts)
- trades 255 | win rate 48% | expectancy $1.94 | t 0.43 | PF 1.07
- gross $1,218.00 | costs $724.00 | NET $494.00
- cost stress x1.5: $0.52/trade
- folds: 12 total, 4 traded, 75% of traded profitable

## Back-to-back evals at 1 micro (INFORMATION under kill criteria v4 - a breach fails that eval only)
- lucid_pro_50k: no breach | evals passed 0 of 1 started
- lucid_pro_50k_owner: no breach | evals passed 0 of 1 started

## Eval readout (INFORMATION ONLY - economics; the verdict uses the hard constraint above)
- lucid_pro_50k: buying one eval after another through the test: 0 passed, 0 failed | starting on every 5th test day: pass 0% (median n/a trading days), fail 0%
- lucid_pro_50k_owner: buying one eval after another through the test: 0 passed, 0 failed | starting on every 5th test day: pass 0% (median n/a trading days), fail 0%

## Lucid eval gate: evals started every few test days, each must pass within the horizon (verdict under v4, information under v5)
- lucid_pro_50k: best size 40 micros -> pass 42%, fail 58%, median 7 trading days to pass (89 evals)
- lucid_pro_50k_owner: best size 8 micros -> pass 25%, fail 63%, median 30 trading days to pass (89 evals)

## Lucid money gate (v5, the verdict): expected $ per eval bought, bootstrapping the test days
- lucid_pro_50k: best size 5 micros (cap payouts) -> expected $114.76 per eval (fee list), pass 31%
- lucid_pro_50k_owner: best size 4 micros (cap payouts) -> expected $111.84 per eval (fee list), pass 30%

## Null tests (share of random alternatives beaten)
- day_shuffle: 86%
- random_direction: 88%
- time_shift: 100%

## Robustness and multiple testing
- one-step parameter perturbations profitable in test: 55%
- deflated Sharpe vs 22 family evaluations ever run: 0.06
- PBO over the full grid (research period): 0.19
- ledger before this run: 1780 trials, 21 family evaluations

## Ablations (component removed -> test expectancy)
- without vol_filter: $-1.17/trade (324 trades, 4 folds) vs $1.94 with it
- without noise_band: $-2.10/trade (671 trades, 4 folds) vs $1.94 with it

## Regimes (stitched test)
| dimension | regime | trades | $/trade | t | PF |
|---|---|---|---|---|---|
| volatility | high | 54 | 3.58 | 0.29 | 1.10 |
| volatility | low | 131 | -4.50 | -0.89 | 0.81 |
| volatility | mid | 70 | 12.71 | 1.36 | 1.49 |
| trend_20d | down | 69 | -15.40 | -1.77 | 0.59 |
| trend_20d | range | 157 | 11.50 | 2.03 | 1.52 |
| trend_20d | up | 29 | -8.58 | -0.70 | 0.73 |
| session | ny | 255 | 1.94 | 0.43 | 1.07 |
| weekday | Friday | 53 | 2.86 | 0.28 | 1.11 |
| weekday | Monday | 40 | -11.86 | -1.09 | 0.65 |
| weekday | Thursday | 63 | -6.57 | -0.78 | 0.78 |
| weekday | Tuesday | 50 | 14.28 | 1.42 | 1.65 |
| weekday | Wednesday | 49 | 10.53 | 0.96 | 1.41 |
| year | 2021 | 3 | -28.37 | -0.34 | 0.57 |
| year | 2022 | 116 | 10.20 | 1.26 | 1.32 |
| year | 2023 | 136 | -4.44 | -0.98 | 0.80 |
| direction | long | 128 | 0.28 | 0.05 | 1.01 |
| direction | short | 127 | 3.60 | 0.54 | 1.13 |

## Walk-forward folds
| fold | train | test | action | pick | train t | val $/trade | test trades | test net |
|---|---|---|---|---|---|---|---|---|
| 0 | 2017-07-11..2019-06-24 | 2019-12-18..2020-06-15 | stand aside (failed validation) | `{"lookback": 10, "mult": 1.5, "check": 60, "stop": "half", "vol": "none"}` | 0.87 | -0.60 |  | n/a |
| 1 | 2018-01-05..2019-12-17 | 2020-06-16..2020-12-08 | stand aside (failed validation) | `{"lookback": 10, "mult": 1.5, "check": 60, "stop": "half", "vol": "none"}` | 0.84 | -5.43 |  | n/a |
| 2 | 2018-07-03..2020-06-15 | 2020-12-09..2021-06-04 | stand aside (failed validation) | `{"lookback": 10, "mult": 1.5, "check": 60, "stop": "half", "vol": "skip_high"}` | 0.73 | -9.47 |  | n/a |
| 3 | 2018-12-27..2020-12-08 | 2021-06-07..2021-11-29 | stand aside (failed validation) | `{"lookback": 10, "mult": 1.5, "check": 60, "stop": "open", "vol": "skip_high"}` | -0.00 | -1.86 |  | n/a |
| 4 | 2019-06-25..2021-06-04 | 2021-11-30..2022-05-26 | traded | `{"lookback": 20, "mult": 1.0, "check": 60, "stop": "open", "vol": "skip_high"}` | 0.87 | 1.75 | 58 | 217.90 |
| 5 | 2019-12-18..2021-11-29 | 2022-05-27..2022-11-18 | traded | `{"lookback": 20, "mult": 1.0, "check": 60, "stop": "open", "vol": "skip_high"}` | 0.63 | 3.76 | 46 | 590.05 |
| 6 | 2020-06-16..2022-05-26 | 2022-11-21..2023-05-17 | traded | `{"lookback": 20, "mult": 1.0, "check": 60, "stop": "open", "vol": "skip_high"}` | 0.54 | 12.83 | 68 | 330.90 |
| 7 | 2020-12-09..2022-11-18 | 2023-05-18..2023-11-09 | traded | `{"lookback": 20, "mult": 1.0, "check": 60, "stop": "open", "vol": "skip_high"}` | 1.38 | 4.87 | 83 | -644.85 |
| 8 | 2021-06-07..2023-05-17 | 2023-11-10..2024-05-08 | stand aside (failed validation) | `{"lookback": 10, "mult": 1.5, "check": 60, "stop": "open", "vol": "skip_high"}` | 1.29 | -6.12 |  | n/a |
| 9 | 2021-11-30..2023-11-09 | 2024-05-09..2024-10-31 | stand aside (failed validation) | `{"lookback": 10, "mult": 1.5, "check": 60, "stop": "open", "vol": "skip_high"}` | 0.96 | -15.03 |  | n/a |
| 10 | 2022-05-27..2024-05-08 | 2024-11-01..2025-04-30 | stand aside (failed validation) | `{"lookback": 10, "mult": 1.5, "check": 60, "stop": "open", "vol": "none"}` | 0.39 | -5.69 |  | n/a |
| 11 | 2022-11-21..2024-10-31 | 2025-05-01..2025-08-28 | stand aside (failed validation) | `{"lookback": 14, "mult": 1.5, "check": 60, "stop": "open", "vol": "skip_high"}` | -0.01 | -6.64 |  | n/a |

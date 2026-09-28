# noise_area_x@v1: **INCONCLUSIVE**

_Run 20260928T060852Z_noise_area_x_v1 | code c474850a1c5a01d0 | data 6e1877dd850847a9 | research ['2010-06-08', '2025-08-28'] | vault from 2025-09-01_

## Hypothesis
REPLICATION (batch 6, frozen 2026-09-27 before any ES or RTY data existed here) of noise_area@v1 on other equity-index futures - identical rule code, grid and ablations; nothing re-tuned. A real effect should appear beyond NQ; one that lives only in NQ is likely noise. Candidate rule fixed now: PASS under kill criteria v5 on one market AND positive stitched-test net expectancy on the other. Tick note: rules round prices to 0.25 (the NQ/ES tick); RTY ticks 0.10, so RTY levels sit on a 0.25 grid (<= 0.15 pt off). Original hypothesis: Intraday momentum beyond the 'noise area' (Zarattini, Aziz & Barbon 2024, 'Beat the Market: An Effective Intraday Momentum Strategy for S&P500 ETF (SPY)'). Hypothesis: ordinary intraday wandering has a typical size for each time of day; a move beyond it signals an order-flow imbalance that tends to persist into the close. Rules: s(t) = mean over the prior `lookback` FULL cash sessions (a 16:00 bar exists; holiday half-days are skipped) of |price(t) / open(09:30) - 1| at the same time of day. Upper band = max(open, prior close) x (1 + mult x s(t)); lower = min(open, prior close) x (1 - mult x s(t)). At each checkpoint (every `check` min from 10:00 to 15:30), if price is above the upper band go long, below the lower band go short (market). Stop: open = back through the day's reference (max/min of open and prior close) | half = halfway back to it. Exit 15:55. SIMPLIFIED vs the paper: a fixed stop instead of the paper's checkpoint exit at max(band, VWAP), and no volatility sizing.

## Why it did not PASS
- oos t-stat 1.52 below PASS bar 2.0
- oos profit factor 1.17 below PASS bar 1.2
- deflated Sharpe 0.33 below PASS bar 0.95
- robustness 0.56 below PASS bar 0.7
- folds positive 0.57 below PASS bar 0.6

## Stitched walk-forward TEST (the only evidence that counts)
- trades 838 | win rate 39% | expectancy $4.64 | t 1.52 | PF 1.17
- gross $6,890.00 | costs $3,005.85 | NET $3,884.15
- cost stress x1.5: $2.84/trade
- folds: 26 total, 14 traded, 57% of traded profitable

## Back-to-back evals at 1 micro (INFORMATION under kill criteria v4 - a breach fails that eval only)
- lucid_pro_50k: no breach | evals passed 1 of 2 started | median days to pass 3114
- lucid_pro_50k_owner: no breach | evals passed 1 of 2 started | median days to pass 3114

## Eval readout (INFORMATION ONLY - economics; the verdict uses the hard constraint above)
- lucid_pro_50k: buying one eval after another through the test: 1 passed, 0 failed (median 3114 trading days to pass) | starting on every 5th test day: pass 93% (median 1,576.00 trading days), fail 0%
- lucid_pro_50k_owner: buying one eval after another through the test: 1 passed, 0 failed (median 3114 trading days to pass) | starting on every 5th test day: pass 93% (median 1,576.00 trading days), fail 0%

## Lucid eval gate: evals started every few test days, each must pass within the horizon (verdict under v4, information under v5)
- lucid_pro_50k: best size 25 micros -> pass 30%, fail 68%, median 8 trading days to pass (341 evals)
- lucid_pro_50k_owner: best size 8 micros -> pass 18%, fail 55%, median 25 trading days to pass (341 evals)

## Lucid money gate (v5, the verdict): expected $ per eval bought, bootstrapping the test days
- lucid_pro_50k: best size 4 micros (cap payouts) -> expected $237.66 per eval (fee list), pass 39%
- lucid_pro_50k_owner: best size 4 micros (cap payouts) -> expected $190.68 per eval (fee list), pass 33%

## Null tests (share of random alternatives beaten)
- day_shuffle: 100%
- random_direction: 100%
- time_shift: 100%

## Robustness and multiple testing
- one-step parameter perturbations profitable in test: 56%
- deflated Sharpe vs 25 family evaluations ever run: 0.33
- PBO over the full grid (research period): 0.83
- ledger before this run: 2722 trials, 24 family evaluations

## Ablations (component removed -> test expectancy)
- without vol_filter: $1.11/trade (371 trades, 6 folds) vs $4.64 with it
- without noise_band: $-2.55/trade (3663 trades, 14 folds) vs $4.64 with it

## Regimes (stitched test)
| dimension | regime | trades | $/trade | t | PF |
|---|---|---|---|---|---|
| volatility | high | 155 | 6.11 | 0.58 | 1.16 |
| volatility | low | 415 | 4.34 | 1.22 | 1.19 |
| volatility | mid | 268 | 4.24 | 0.85 | 1.15 |
| trend_20d | down | 98 | 0.33 | 0.02 | 1.01 |
| trend_20d | range | 497 | 7.92 | 2.09 | 1.29 |
| trend_20d | up | 243 | -0.34 | -0.08 | 0.98 |
| session | ny | 838 | 4.64 | 1.52 | 1.17 |
| weekday | Friday | 179 | 8.70 | 1.19 | 1.29 |
| weekday | Monday | 131 | -3.46 | -0.57 | 0.87 |
| weekday | Thursday | 202 | 0.42 | 0.08 | 1.02 |
| weekday | Tuesday | 162 | 1.03 | 0.18 | 1.04 |
| weekday | Wednesday | 164 | 15.41 | 1.72 | 1.65 |
| year | 2012 | 10 | 10.55 | 1.04 | 2.23 |
| year | 2013 | 89 | -0.35 | -0.11 | 0.97 |
| year | 2014 | 41 | -2.37 | -0.58 | 0.81 |
| year | 2015 | 20 | 7.05 | 0.54 | 1.32 |
| year | 2016 | 20 | -14.32 | -1.57 | 0.43 |
| year | 2018 | 45 | 1.13 | 0.14 | 1.07 |
| year | 2019 | 56 | -4.85 | -0.70 | 0.79 |
| year | 2020 | 20 | -5.83 | -0.29 | 0.85 |
| year | 2021 | 99 | 1.84 | 0.22 | 1.06 |
| year | 2022 | 85 | 9.18 | 0.74 | 1.22 |
| year | 2023 | 211 | 4.56 | 0.92 | 1.17 |
| year | 2024 | 77 | 22.44 | 1.91 | 1.96 |
| year | 2025 | 65 | 11.36 | 0.50 | 1.22 |
| direction | long | 429 | 10.29 | 2.39 | 1.45 |
| direction | short | 409 | -1.29 | -0.30 | 0.96 |

## Walk-forward folds
| fold | train | test | action | pick | train t | val $/trade | test trades | test net |
|---|---|---|---|---|---|---|---|---|
| 0 | 2010-06-08..2012-05-17 | 2012-11-12..2013-05-14 | traded | `{"lookback": 20, "mult": 1.5, "check": 60, "stop": "half", "vol": "none"}` | 0.32 | 6.67 | 43 | 191.90 |
| 1 | 2010-12-01..2012-11-09 | 2013-05-15..2013-11-11 | traded | `{"lookback": 20, "mult": 1.5, "check": 60, "stop": "half", "vol": "skip_high"}` | 1.17 | 6.49 | 56 | -117.70 |
| 2 | 2011-05-30..2013-05-14 | 2013-11-12..2014-05-14 | stand aside (failed validation) | `{"lookback": 10, "mult": 1.5, "check": 60, "stop": "half", "vol": "skip_high"}` | 1.85 | -0.06 |  | n/a |
| 3 | 2011-11-22..2013-11-11 | 2014-05-15..2014-11-13 | traded | `{"lookback": 10, "mult": 1.5, "check": 60, "stop": "half", "vol": "skip_high"}` | 1.38 | 3.30 | 41 | -97.20 |
| 4 | 2012-05-18..2014-05-14 | 2014-11-14..2015-05-13 | stand aside (failed validation) | `{"lookback": 10, "mult": 1.5, "check": 60, "stop": "half", "vol": "skip_high"}` | 1.55 | -2.37 |  | n/a |
| 5 | 2012-11-12..2014-11-13 | 2015-05-14..2015-11-05 | stand aside (failed validation) | `{"lookback": 14, "mult": 1.5, "check": 30, "stop": "open", "vol": "skip_high"}` | 1.10 | -1.58 |  | n/a |
| 6 | 2013-05-15..2015-05-13 | 2015-11-06..2016-05-04 | traded | `{"lookback": 20, "mult": 1.5, "check": 30, "stop": "open", "vol": "skip_high"}` | 0.38 | 4.90 | 40 | -145.50 |
| 7 | 2013-11-12..2015-11-05 | 2016-05-05..2016-10-27 | stand aside (failed validation) | `{"lookback": 20, "mult": 1.5, "check": 30, "stop": "open", "vol": "skip_high"}` | 0.98 | -3.64 |  | n/a |
| 8 | 2014-05-15..2016-05-04 | 2016-10-28..2017-04-26 | stand aside (failed validation) | `{"lookback": 10, "mult": 1.5, "check": 30, "stop": "open", "vol": "skip_high"}` | 0.54 | -7.35 |  | n/a |
| 9 | 2014-11-14..2016-10-27 | 2017-04-27..2017-10-19 | stand aside (failed validation) | `{"lookback": 10, "mult": 1.5, "check": 30, "stop": "half", "vol": "skip_high"}` | -0.07 | -3.66 |  | n/a |
| 10 | 2015-05-14..2017-04-26 | 2017-10-20..2018-04-18 | stand aside (failed validation) | `{"lookback": 14, "mult": 1.5, "check": 60, "stop": "half", "vol": "none"}` | -0.25 | -0.20 |  | n/a |
| 11 | 2015-11-06..2017-10-19 | 2018-04-19..2018-10-10 | traded | `{"lookback": 14, "mult": 1.5, "check": 60, "stop": "half", "vol": "none"}` | 0.17 | 15.80 | 45 | 51.00 |
| 12 | 2016-05-05..2018-04-18 | 2018-10-11..2019-04-08 | stand aside (failed validation) | `{"lookback": 10, "mult": 1.5, "check": 60, "stop": "half", "vol": "none"}` | 1.29 | -0.90 |  | n/a |
| 13 | 2016-10-28..2018-10-10 | 2019-04-09..2019-10-02 | traded | `{"lookback": 10, "mult": 1.5, "check": 60, "stop": "half", "vol": "none"}` | 1.08 | 8.51 | 56 | -271.45 |
| 14 | 2017-04-27..2019-04-08 | 2019-10-03..2020-03-30 | stand aside (failed validation) | `{"lookback": 10, "mult": 1.5, "check": 60, "stop": "half", "vol": "none"}` | 1.56 | -4.85 |  | n/a |
| 15 | 2017-10-20..2019-10-02 | 2020-03-31..2020-09-23 | stand aside (failed validation) | `{"lookback": 14, "mult": 1.5, "check": 30, "stop": "half", "vol": "none"}` | 1.58 | -17.24 |  | n/a |
| 16 | 2018-04-19..2020-03-30 | 2020-09-24..2021-03-22 | traded | `{"lookback": 20, "mult": 1.5, "check": 30, "stop": "open", "vol": "none"}` | 0.78 | 21.57 | 44 | -248.55 |
| 17 | 2018-10-11..2020-09-23 | 2021-03-23..2021-09-14 | traded | `{"lookback": 10, "mult": 1.5, "check": 60, "stop": "open", "vol": "skip_high"}` | 1.24 | 13.54 | 41 | 509.05 |
| 18 | 2019-04-09..2021-03-22 | 2021-09-15..2022-03-10 | traded | `{"lookback": 10, "mult": 1.0, "check": 60, "stop": "half", "vol": "skip_high"}` | 1.63 | 8.46 | 57 | -991.90 |
| 19 | 2019-10-03..2021-09-14 | 2022-03-11..2022-09-05 | stand aside (failed validation) | `{"lookback": 14, "mult": 1.0, "check": 60, "stop": "half", "vol": "skip_high"}` | 2.57 | -12.70 |  | n/a |
| 20 | 2020-03-31..2022-03-10 | 2022-09-06..2023-03-02 | traded | `{"lookback": 14, "mult": 1.0, "check": 30, "stop": "half", "vol": "none"}` | 2.45 | 28.20 | 87 | 1,744.60 |
| 21 | 2020-09-24..2022-09-05 | 2023-03-03..2023-08-25 | traded | `{"lookback": 14, "mult": 1.0, "check": 30, "stop": "half", "vol": "none"}` | 3.05 | 20.05 | 101 | 950.80 |
| 22 | 2021-03-23..2023-03-02 | 2023-08-28..2024-02-21 | traded | `{"lookback": 14, "mult": 1.0, "check": 30, "stop": "half", "vol": "none"}` | 3.06 | 9.41 | 116 | 234.05 |
| 23 | 2021-09-15..2023-08-25 | 2024-02-22..2024-08-16 | stand aside (failed validation) | `{"lookback": 10, "mult": 1.5, "check": 30, "stop": "half", "vol": "none"}` | 3.10 | -2.63 |  | n/a |
| 24 | 2022-03-11..2024-02-21 | 2024-08-19..2025-02-12 | traded | `{"lookback": 14, "mult": 1.0, "check": 30, "stop": "half", "vol": "skip_high"}` | 2.79 | 3.28 | 53 | 1,417.40 |
| 25 | 2022-09-06..2024-08-16 | 2025-02-13..2025-08-08 | traded | `{"lookback": 20, "mult": 1.5, "check": 30, "stop": "half", "vol": "none"}` | 1.90 | 15.99 | 58 | 657.65 |

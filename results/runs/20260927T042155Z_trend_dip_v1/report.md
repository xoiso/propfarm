# trend_dip@v1: **FAIL**

_Run 20260927T042155Z_trend_dip_v1 | code 0af24bb29a5c3b0b | data db95f4d5db35e3eb | research ['2010-06-08', '2025-08-28'] | vault from 2025-09-01_

## Hypothesis
Buy dips in an uptrend, sell rips in a downtrend (intraday execution of a daily-trend pullback). Hypothesis: the daily trend reflects persistent flows; intraday moves AGAINST it are mostly liquidity-driven and partly revert, while moves with it continue - so fade intraday extremes only in the trend's direction. CONTAMINATION NOTE: the long-only profit of iv_walls v2 (buying the lower band, 2021-2025 test windows) motivated this family; its 2021-2025 test windows are therefore not independent evidence - the 2012-2021 windows are. Rules: trend = sign(prior close vs its n-day SMA). Band = prior settle -/+ z x sigma_pts. Uptrend: limit buy at the lower band; downtrend: limit sell at the upper band; live 09:31-15:00. Stop stop_sig x sigma_pts beyond the entry. Target: settle = back to the prior settle | none. Exit 15:55. (n = 0, ablation only: no trend filter, both bands.)

## Why it FAILED
- stitched test expectancy $-11.38/trade is not positive after costs
- stitched test t-stat -1.98 < 1.0
- loses money at 1.5x costs ($-12.47/trade)
- null test 'day_shuffle': beats only 0% of random alternatives
- null test 'random_direction': beats only 4% of random alternatives
- null test 'time_shift': beats only 0% of random alternatives
- parameter spike: only 16% of one-step perturbations profitable in test
- only 14% of traded walk-forward folds profitable
- prop hard constraint lucid_pro_50k: max loss hit intraday in eval #1 on 2019-08-16 (after 0 passed eval(s))
- prop hard constraint lucid_pro_50k_owner: max loss hit intraday in eval #1 on 2019-08-16 (after 0 passed eval(s))
- catastrophic regime trend_20d=range: 274 trades, t -2.10
- catastrophic regime weekday=Wednesday: 82 trades, t -2.66
- catastrophic regime year=2015: 44 trades, t -2.16
- catastrophic regime direction=short: 106 trades, t -4.28

## Stitched walk-forward TEST (the only evidence that counts)
- trades 422 | win rate 36% | expectancy $-11.38 | t -1.98 | PF 0.76
- gross $-3,887.50 | costs $916.90 | NET $-4,804.40
- cost stress x1.5: $-12.47/trade
- folds: 26 total, 7 traded, 14% of traded profitable

## Prop-firm hard constraints (consecutive evals over the whole test; any breach = FAIL)
- lucid_pro_50k: BREACHED max loss hit intraday in eval #1 on 2019-08-16 | evals passed 0 of 1 started
- lucid_pro_50k_owner: BREACHED max loss hit intraday in eval #1 on 2019-08-16 | evals passed 0 of 1 started

## Eval readout (INFORMATION ONLY - economics; the verdict uses the hard constraint above)
- lucid_pro_50k: buying one eval after another through the test: 0 passed, 3 failed | starting on every 5th test day: pass 0% (median n/a trading days), fail 85%
- lucid_pro_50k_owner: buying one eval after another through the test: 0 passed, 3 failed | starting on every 5th test day: pass 0% (median n/a trading days), fail 85%

## Null tests (share of random alternatives beaten)
- day_shuffle: 0%
- random_direction: 4%
- time_shift: 0%

## Robustness and multiple testing
- one-step parameter perturbations profitable in test: 16%
- deflated Sharpe vs 15 family evaluations ever run: 0.00
- PBO over the full grid (research period): 0.58
- ledger before this run: 1617 trials, 14 family evaluations

## Ablations (component removed -> test expectancy)
- without trend_filter: $-7.87/trade (793 trades, 7 folds) vs $-11.38 with it

## Regimes (stitched test)
| dimension | regime | trades | $/trade | t | PF |
|---|---|---|---|---|---|
| volatility | high | 101 | -23.13 | -1.85 | 0.62 |
| volatility | low | 175 | -1.76 | -0.19 | 0.96 |
| volatility | mid | 146 | -14.80 | -1.68 | 0.69 |
| trend_20d | down | 17 | -41.77 | -1.95 | 0.32 |
| trend_20d | range | 274 | -15.27 | -2.10 | 0.70 |
| trend_20d | up | 131 | 0.69 | 0.07 | 1.02 |
| session | ny | 422 | -11.38 | -1.98 | 0.76 |
| weekday | Friday | 86 | -14.73 | -1.09 | 0.73 |
| weekday | Monday | 67 | -11.80 | -0.96 | 0.72 |
| weekday | Thursday | 91 | 1.88 | 0.13 | 1.05 |
| weekday | Tuesday | 96 | -6.42 | -0.50 | 0.86 |
| weekday | Wednesday | 82 | -28.08 | -2.66 | 0.48 |
| year | 2014 | 14 | -12.24 | -2.37 | 0.22 |
| year | 2015 | 44 | -11.13 | -2.16 | 0.49 |
| year | 2016 | 49 | -5.37 | -1.36 | 0.62 |
| year | 2018 | 68 | -5.00 | -0.56 | 0.85 |
| year | 2019 | 68 | -12.73 | -1.55 | 0.63 |
| year | 2020 | 60 | -23.24 | -1.08 | 0.72 |
| year | 2023 | 100 | -19.38 | -1.15 | 0.74 |
| year | 2024 | 19 | 34.60 | 0.82 | 1.72 |
| direction | long | 316 | -0.76 | -0.11 | 0.98 |
| direction | short | 106 | -43.05 | -4.28 | 0.32 |

## Walk-forward folds
| fold | train | test | action | pick | train t | val $/trade | test trades | test net |
|---|---|---|---|---|---|---|---|---|
| 0 | 2010-06-08..2012-05-17 | 2012-11-12..2013-05-14 | stand aside (failed validation) | `{"n": 20, "z": 1.0, "stop_sig": 0.5, "target": "none"}` | 0.64 | -6.02 |  | n/a |
| 1 | 2010-12-01..2012-11-09 | 2013-05-15..2013-11-11 | stand aside (failed validation) | `{"n": 20, "z": 1.0, "stop_sig": 0.5, "target": "settle"}` | 0.11 | -8.01 |  | n/a |
| 2 | 2011-05-30..2013-05-14 | 2013-11-12..2014-05-14 | stand aside (failed validation) | `{"n": 20, "z": 1.0, "stop_sig": 0.5, "target": "none"}` | -0.12 | -3.68 |  | n/a |
| 3 | 2011-11-22..2013-11-11 | 2014-05-15..2014-11-13 | stand aside (failed validation) | `{"n": 50, "z": 0.5, "stop_sig": 1.0, "target": "settle"}` | 0.11 | -8.62 |  | n/a |
| 4 | 2012-05-18..2014-05-14 | 2014-11-14..2015-05-13 | traded | `{"n": 50, "z": 0.5, "stop_sig": 0.5, "target": "settle"}` | -0.74 | 1.04 | 58 | -661.10 |
| 5 | 2012-11-12..2014-11-13 | 2015-05-14..2015-11-05 | stand aside (failed validation) | `{"n": 100, "z": 0.75, "stop_sig": 0.5, "target": "settle"}` | -0.08 | -4.01 |  | n/a |
| 6 | 2013-05-15..2015-05-13 | 2015-11-06..2016-05-04 | stand aside (failed validation) | `{"n": 100, "z": 0.75, "stop_sig": 0.5, "target": "settle"}` | -0.08 | -8.71 |  | n/a |
| 7 | 2013-11-12..2015-11-05 | 2016-05-05..2016-10-27 | traded | `{"n": 20, "z": 0.75, "stop_sig": 0.5, "target": "none"}` | -0.68 | 0.51 | 49 | -263.05 |
| 8 | 2014-05-15..2016-05-04 | 2016-10-28..2017-04-26 | stand aside (failed validation) | `{"n": 20, "z": 0.5, "stop_sig": 1.0, "target": "settle"}` | 0.21 | -0.27 |  | n/a |
| 9 | 2014-11-14..2016-10-27 | 2017-04-27..2017-10-19 | stand aside (failed validation) | `{"n": 20, "z": 0.5, "stop_sig": 1.0, "target": "settle"}` | -0.02 | -6.65 |  | n/a |
| 10 | 2015-05-14..2017-04-26 | 2017-10-20..2018-04-18 | stand aside (failed validation) | `{"n": 20, "z": 0.5, "stop_sig": 1.0, "target": "settle"}` | 0.37 | -6.12 |  | n/a |
| 11 | 2015-11-06..2017-10-19 | 2018-04-19..2018-10-10 | traded | `{"n": 20, "z": 0.5, "stop_sig": 1.0, "target": "settle"}` | -0.03 | 4.50 | 68 | -339.85 |
| 12 | 2016-05-05..2018-04-18 | 2018-10-11..2019-04-08 | stand aside (failed validation) | `{"n": 100, "z": 0.5, "stop_sig": 0.5, "target": "settle"}` | 0.16 | -1.98 |  | n/a |
| 13 | 2016-10-28..2018-10-10 | 2019-04-09..2019-10-02 | traded | `{"n": 100, "z": 0.5, "stop_sig": 0.5, "target": "settle"}` | 0.27 | 20.81 | 68 | -865.60 |
| 14 | 2017-04-27..2019-04-08 | 2019-10-03..2020-03-30 | stand aside (failed validation) | `{"n": 100, "z": 0.5, "stop_sig": 0.5, "target": "settle"}` | 1.75 | -12.73 |  | n/a |
| 15 | 2017-10-20..2019-10-02 | 2020-03-31..2020-09-23 | traded | `{"n": 100, "z": 0.5, "stop_sig": 0.5, "target": "settle"}` | 0.59 | 19.04 | 60 | -1,394.25 |
| 16 | 2018-04-19..2020-03-30 | 2020-09-24..2021-03-22 | stand aside (failed validation) | `{"n": 100, "z": 0.5, "stop_sig": 0.5, "target": "settle"}` | 1.06 | -23.24 |  | n/a |
| 17 | 2018-10-11..2020-09-23 | 2021-03-23..2021-09-14 | stand aside (failed validation) | `{"n": 20, "z": 0.5, "stop_sig": 0.5, "target": "none"}` | 0.62 | -9.72 |  | n/a |
| 18 | 2019-04-09..2021-03-22 | 2021-09-15..2022-03-10 | stand aside (failed validation) | `{"n": 20, "z": 0.75, "stop_sig": 0.5, "target": "settle"}` | 0.82 | -5.62 |  | n/a |
| 19 | 2019-10-03..2021-09-14 | 2022-03-11..2022-09-05 | stand aside (failed validation) | `{"n": 20, "z": 0.75, "stop_sig": 0.5, "target": "settle"}` | 1.02 | -58.03 |  | n/a |
| 20 | 2020-03-31..2022-03-10 | 2022-09-06..2023-03-02 | stand aside (failed validation) | `{"n": 100, "z": 1.0, "stop_sig": 0.5, "target": "none"}` | 0.13 | -79.08 |  | n/a |
| 21 | 2020-09-24..2022-09-05 | 2023-03-03..2023-08-25 | traded | `{"n": 50, "z": 0.5, "stop_sig": 0.5, "target": "none"}` | -0.55 | 50.65 | 64 | 689.70 |
| 22 | 2021-03-23..2023-03-02 | 2023-08-28..2024-02-21 | traded | `{"n": 100, "z": 0.5, "stop_sig": 0.5, "target": "none"}` | 0.94 | 16.52 | 55 | -1,970.25 |
| 23 | 2021-09-15..2023-08-25 | 2024-02-22..2024-08-16 | stand aside (failed validation) | `{"n": 100, "z": 0.5, "stop_sig": 0.5, "target": "none"}` | 1.09 | -35.82 |  | n/a |
| 24 | 2022-03-11..2024-02-21 | 2024-08-19..2025-02-12 | stand aside (failed validation) | `{"n": 100, "z": 0.75, "stop_sig": 0.5, "target": "none"}` | 0.58 | -6.84 |  | n/a |
| 25 | 2022-09-06..2024-08-16 | 2025-02-13..2025-08-08 | stand aside (failed validation) | `{"n": 20, "z": 0.75, "stop_sig": 0.5, "target": "settle"}` | 1.30 | -30.17 |  | n/a |

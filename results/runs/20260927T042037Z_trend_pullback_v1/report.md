# trend_pullback@v1: **FAIL**

_Run 20260927T042037Z_trend_pullback_v1 | code 0af24bb29a5c3b0b | data db95f4d5db35e3eb | research ['2010-06-08', '2025-08-28'] | vault from 2025-09-01_

## Hypothesis
First-hour trend, pullback entry. Hypothesis: when the first hour moves decisively (09:30 open -> 10:30 beyond k x sigma), the day's order-flow imbalance tends to persist into the afternoon (trend days). Instead of chasing the extreme, a limit order at a partial retracement of the first-hour move joins the trend at a better price, which should raise the win rate. Counter-view: a deep retracement means the move failed. Rules: m = last price at 10:30 - 09:30 open. If |m| >= k x sigma_pts: limit order WITH the move at open + (1 - retrace) x m, live 10:30-13:00. Stop: open = the move fully reversed (1 tick beyond the 09:30 open) | sig = 0.35 x sigma_pts beyond the entry. Exit: 15:55, or trail = trailing stop at the initial risk (plus 15:55).

## Why it FAILED
- stitched test expectancy $-13.45/trade is not positive after costs
- stitched test t-stat -1.03 < 1.0
- loses money at 1.5x costs ($-14.61/trade)
- null test 'day_shuffle': beats only 7% of random alternatives
- null test 'random_direction': beats only 12% of random alternatives
- null test 'time_shift': beats only 33% of random alternatives
- parameter spike: only 21% of one-step perturbations profitable in test
- only 33% of traded walk-forward folds profitable
- prop hard constraint lucid_pro_50k: max loss hit intraday in eval #1 on 2025-03-11 (after 0 passed eval(s))
- prop hard constraint lucid_pro_50k_owner: max loss hit intraday in eval #1 on 2025-03-11 (after 0 passed eval(s))

## Stitched walk-forward TEST (the only evidence that counts)
- trades 125 | win rate 29% | expectancy $-13.45 | t -1.03 | PF 0.75
- gross $-1,389.00 | costs $291.75 | NET $-1,680.75
- cost stress x1.5: $-14.61/trade
- folds: 26 total, 6 traded, 33% of traded profitable

## Prop-firm hard constraints (consecutive evals over the whole test; any breach = FAIL)
- lucid_pro_50k: BREACHED max loss hit intraday in eval #1 on 2025-03-11 | evals passed 0 of 1 started
- lucid_pro_50k_owner: BREACHED max loss hit intraday in eval #1 on 2025-03-11 | evals passed 0 of 1 started

## Eval readout (INFORMATION ONLY - economics; the verdict uses the hard constraint above)
- lucid_pro_50k: buying one eval after another through the test: 0 passed, 1 failed | starting on every 5th test day: pass 0% (median n/a trading days), fail 57%
- lucid_pro_50k_owner: buying one eval after another through the test: 0 passed, 1 failed | starting on every 5th test day: pass 0% (median n/a trading days), fail 57%

## Null tests (share of random alternatives beaten)
- day_shuffle: 7%
- random_direction: 12%
- time_shift: 33%

## Robustness and multiple testing
- one-step parameter perturbations profitable in test: 21%
- deflated Sharpe vs 13 family evaluations ever run: 0.01
- PBO over the full grid (research period): 0.38
- ledger before this run: 1553 trials, 12 family evaluations

## Ablations (component removed -> test expectancy)
- without trailing_exit: $-11.32/trade (62 trades, 4 folds) vs $-13.45 with it

## Regimes (stitched test)
| dimension | regime | trades | $/trade | t | PF |
|---|---|---|---|---|---|
| volatility | high | 40 | -32.35 | -0.97 | 0.64 |
| volatility | low | 53 | -10.22 | -0.84 | 0.72 |
| volatility | mid | 32 | 4.85 | 0.23 | 1.12 |
| trend_20d | down | 22 | -3.11 | -0.05 | 0.97 |
| trend_20d | range | 56 | -24.88 | -1.55 | 0.56 |
| trend_20d | up | 47 | -4.66 | -0.38 | 0.84 |
| session | ny | 125 | -13.45 | -1.03 | 0.75 |
| weekday | Friday | 25 | 12.97 | 0.42 | 1.25 |
| weekday | Monday | 21 | 7.91 | 0.20 | 1.16 |
| weekday | Thursday | 32 | 14.53 | 0.53 | 1.39 |
| weekday | Tuesday | 24 | -37.82 | -1.66 | 0.37 |
| weekday | Wednesday | 23 | -75.15 | -3.85 | 0.07 |
| year | 2016 | 1 | 46.55 | n/a | inf |
| year | 2017 | 27 | -6.91 | -3.27 | 0.22 |
| year | 2019 | 11 | -4.72 | -0.34 | 0.80 |
| year | 2020 | 11 | -51.95 | -1.32 | 0.34 |
| year | 2021 | 18 | -18.64 | -0.98 | 0.55 |
| year | 2022 | 11 | -10.81 | -0.21 | 0.81 |
| year | 2024 | 5 | 19.55 | 0.25 | 1.44 |
| year | 2025 | 41 | -13.67 | -0.40 | 0.85 |
| direction | long | 62 | -19.64 | -1.05 | 0.67 |
| direction | short | 63 | -7.35 | -0.40 | 0.85 |

## Walk-forward folds
| fold | train | test | action | pick | train t | val $/trade | test trades | test net |
|---|---|---|---|---|---|---|---|---|
| 0 | 2010-06-08..2012-05-17 | 2012-11-12..2013-05-14 | stand aside (failed validation) | `{"k": 0.6, "retrace": 0.382, "stop": "sig", "exit": "15:55"}` | -0.04 | -13.25 |  | n/a |
| 1 | 2010-12-01..2012-11-09 | 2013-05-15..2013-11-11 | stand aside (failed validation) | `{"k": 0.4, "retrace": 0.382, "stop": "sig", "exit": "trail"}` | -0.89 | -0.10 |  | n/a |
| 2 | 2011-05-30..2013-05-14 | 2013-11-12..2014-05-14 | stand aside (failed validation) | `{"k": 0.25, "retrace": 0.382, "stop": "sig", "exit": "15:55"}` | -1.27 | -6.16 |  | n/a |
| 3 | 2011-11-22..2013-11-11 | 2014-05-15..2014-11-13 | stand aside (failed validation) | `{"k": 0.25, "retrace": 0.5, "stop": "sig", "exit": "15:55"}` | -2.23 | -6.58 |  | n/a |
| 4 | 2012-05-18..2014-05-14 | 2014-11-14..2015-05-13 | stand aside (failed validation) | `{"k": 0.6, "retrace": 0.382, "stop": "open", "exit": "trail"}` | -0.45 | -7.48 |  | n/a |
| 5 | 2012-11-12..2014-11-13 | 2015-05-14..2015-11-05 | stand aside (failed validation) | `{"k": 0.6, "retrace": 0.382, "stop": "open", "exit": "trail"}` | -0.33 | -4.77 |  | n/a |
| 6 | 2013-05-15..2015-05-13 | 2015-11-06..2016-05-04 | stand aside (failed validation) | `{"k": 0.6, "retrace": 0.382, "stop": "sig", "exit": "15:55"}` | -0.11 | -20.95 |  | n/a |
| 7 | 2013-11-12..2015-11-05 | 2016-05-05..2016-10-27 | stand aside (failed validation) | `{"k": 0.6, "retrace": 0.382, "stop": "sig", "exit": "15:55"}` | -0.56 | -18.81 |  | n/a |
| 8 | 2014-05-15..2016-05-04 | 2016-10-28..2017-04-26 | traded | `{"k": 0.6, "retrace": 0.618, "stop": "open", "exit": "trail"}` | 0.44 | 1.09 | 11 | 14.05 |
| 9 | 2014-11-14..2016-10-27 | 2017-04-27..2017-10-19 | traded | `{"k": 0.4, "retrace": 0.618, "stop": "open", "exit": "trail"}` | -0.61 | 2.12 | 17 | -154.15 |
| 10 | 2015-05-14..2017-04-26 | 2017-10-20..2018-04-18 | stand aside (failed validation) | `{"k": 0.4, "retrace": 0.618, "stop": "sig", "exit": "trail"}` | 0.56 | -10.07 |  | n/a |
| 11 | 2015-11-06..2017-10-19 | 2018-04-19..2018-10-10 | stand aside (failed validation) | `{"k": 0.4, "retrace": 0.618, "stop": "sig", "exit": "trail"}` | 0.17 | -11.66 |  | n/a |
| 12 | 2016-05-05..2018-04-18 | 2018-10-11..2019-04-08 | stand aside (failed validation) | `{"k": 0.25, "retrace": 0.5, "stop": "sig", "exit": "15:55"}` | 1.14 | -12.14 |  | n/a |
| 13 | 2016-10-28..2018-10-10 | 2019-04-09..2019-10-02 | stand aside (failed validation) | `{"k": 0.4, "retrace": 0.382, "stop": "open", "exit": "15:55"}` | 0.98 | -17.64 |  | n/a |
| 14 | 2017-04-27..2019-04-08 | 2019-10-03..2020-03-30 | traded | `{"k": 0.4, "retrace": 0.5, "stop": "open", "exit": "15:55"}` | 0.43 | 3.73 | 22 | -623.40 |
| 15 | 2017-10-20..2019-10-02 | 2020-03-31..2020-09-23 | stand aside (failed validation) | `{"k": 0.4, "retrace": 0.5, "stop": "open", "exit": "15:55"}` | 0.54 | -28.34 |  | n/a |
| 16 | 2018-04-19..2020-03-30 | 2020-09-24..2021-03-22 | stand aside (failed validation) | `{"k": 0.4, "retrace": 0.618, "stop": "sig", "exit": "trail"}` | -0.28 | -36.14 |  | n/a |
| 17 | 2018-10-11..2020-09-23 | 2021-03-23..2021-09-14 | stand aside (failed validation) | `{"k": 0.25, "retrace": 0.618, "stop": "sig", "exit": "trail"}` | -0.47 | -15.99 |  | n/a |
| 18 | 2019-04-09..2021-03-22 | 2021-09-15..2022-03-10 | traded | `{"k": 0.4, "retrace": 0.382, "stop": "sig", "exit": "trail"}` | -0.31 | 38.76 | 29 | -454.55 |
| 19 | 2019-10-03..2021-09-14 | 2022-03-11..2022-09-05 | stand aside (failed validation) | `{"k": 0.4, "retrace": 0.382, "stop": "sig", "exit": "trail"}` | 0.52 | -15.67 |  | n/a |
| 20 | 2020-03-31..2022-03-10 | 2022-09-06..2023-03-02 | stand aside (failed validation) | `{"k": 0.4, "retrace": 0.382, "stop": "sig", "exit": "trail"}` | 0.53 | -29.32 |  | n/a |
| 21 | 2020-09-24..2022-09-05 | 2023-03-03..2023-08-25 | stand aside (failed validation) | `{"k": 0.6, "retrace": 0.382, "stop": "sig", "exit": "15:55"}` | 0.78 | -65.26 |  | n/a |
| 22 | 2021-03-23..2023-03-02 | 2023-08-28..2024-02-21 | stand aside (failed validation) | `{"k": 0.25, "retrace": 0.382, "stop": "sig", "exit": "15:55"}` | 0.60 | -2.84 |  | n/a |
| 23 | 2021-09-15..2023-08-25 | 2024-02-22..2024-08-16 | traded | `{"k": 0.6, "retrace": 0.382, "stop": "sig", "exit": "trail"}` | 0.09 | 1.36 | 5 | 97.75 |
| 24 | 2022-03-11..2024-02-21 | 2024-08-19..2025-02-12 | stand aside (failed validation) | `{"k": 0.25, "retrace": 0.5, "stop": "open", "exit": "15:55"}` | 0.96 | -15.04 |  | n/a |
| 25 | 2022-09-06..2024-08-16 | 2025-02-13..2025-08-08 | traded | `{"k": 0.25, "retrace": 0.382, "stop": "sig", "exit": "15:55"}` | 1.61 | 2.92 | 41 | -560.45 |

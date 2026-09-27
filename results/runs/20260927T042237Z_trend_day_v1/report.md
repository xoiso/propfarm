# trend_day@v1: **FAIL**

_Run 20260927T042237Z_trend_day_v1 | code 0af24bb29a5c3b0b | data db95f4d5db35e3eb | research ['2010-06-08', '2025-08-28'] | vault from 2025-09-01_

## Hypothesis
Time-series momentum as day trades (Moskowitz, Ooi & Pedersen 2012, 'Time series momentum', JFE), adapted to a flat-every-night prop account. Hypothesis: futures returns are positively autocorrelated over weeks to months; holding the trend direction during the cash session - only on days whose opening move agrees with the trend - keeps the with-trend exposure while meeting the 16:45 flat rule. Rules: trend = sign of the n-day return of daily closes (as of the prior session). At `entry` (10:00 | 10:30), if the move since the 09:30 open agrees with the trend (confirm = agree) - or always (confirm = none) - go with the trend (market). Stop stop_sig x sigma_pts; optional trailing stop at the initial risk; exit 15:55.

## Why it FAILED
- stitched test expectancy $-0.19/trade is not positive after costs
- stitched test t-stat -0.05 < 1.0
- loses money at 1.5x costs ($-1.43/trade)
- null test 'day_shuffle': beats only 55% of random alternatives
- null test 'random_direction': beats only 65% of random alternatives
- null test 'time_shift': beats only 78% of random alternatives
- prop hard constraint lucid_pro_50k: max loss hit intraday in eval #1 on 2025-05-16 (after 0 passed eval(s))
- prop hard constraint lucid_pro_50k_owner: max loss hit intraday in eval #1 on 2024-10-07 (after 0 passed eval(s))
- catastrophic regime trend_20d=down: 84 trades, t -2.53

## Stitched walk-forward TEST (the only evidence that counts)
- trades 1116 | win rate 41% | expectancy $-0.19 | t -0.05 | PF 1.00
- gross $2,554.80 | costs $2,765.70 | NET $-210.90
- cost stress x1.5: $-1.43/trade
- folds: 26 total, 15 traded, 53% of traded profitable

## Prop-firm hard constraints (consecutive evals over the whole test; any breach = FAIL)
- lucid_pro_50k: BREACHED max loss hit intraday in eval #1 on 2025-05-16 | evals passed 0 of 1 started
- lucid_pro_50k_owner: BREACHED max loss hit intraday in eval #1 on 2024-10-07 | evals passed 0 of 1 started

## Eval readout (INFORMATION ONLY - economics; the verdict uses the hard constraint above)
- lucid_pro_50k: buying one eval after another through the test: 0 passed, 1 failed | starting on every 5th test day: pass 81% (median 1,668.00 trading days), fail 17%
- lucid_pro_50k_owner: buying one eval after another through the test: 0 passed, 2 failed | starting on every 5th test day: pass 81% (median 1,668.00 trading days), fail 17%

## Null tests (share of random alternatives beaten)
- day_shuffle: 55%
- random_direction: 65%
- time_shift: 78%

## Robustness and multiple testing
- one-step parameter perturbations profitable in test: 53%
- deflated Sharpe vs 16 family evaluations ever run: 0.03
- PBO over the full grid (research period): 0.00
- ledger before this run: 1657 trials, 15 family evaluations

## Ablations (component removed -> test expectancy)
- without open_confirmation: $-4.56/trade (1509 trades, 12 folds) vs $-0.19 with it
- without trailing_stop: $0.79/trade (626 trades, 9 folds) vs $-0.19 with it

## Regimes (stitched test)
| dimension | regime | trades | $/trade | t | PF |
|---|---|---|---|---|---|
| volatility | high | 397 | -6.32 | -0.78 | 0.89 |
| volatility | low | 372 | -1.36 | -0.21 | 0.97 |
| volatility | mid | 347 | 8.08 | 1.17 | 1.21 |
| trend_20d | down | 84 | -35.67 | -2.53 | 0.49 |
| trend_20d | range | 746 | 3.04 | 0.55 | 1.06 |
| trend_20d | up | 286 | 1.82 | 0.28 | 1.05 |
| session | ny | 1116 | -0.19 | -0.05 | 1.00 |
| weekday | Friday | 221 | -5.91 | -0.56 | 0.89 |
| weekday | Monday | 219 | -8.51 | -1.03 | 0.82 |
| weekday | Thursday | 236 | 3.52 | 0.40 | 1.08 |
| weekday | Tuesday | 211 | 7.36 | 0.77 | 1.17 |
| weekday | Wednesday | 229 | 2.51 | 0.27 | 1.05 |
| year | 2012 | 34 | -4.62 | -1.11 | 0.61 |
| year | 2013 | 92 | -3.33 | -1.55 | 0.67 |
| year | 2014 | 65 | 1.82 | 0.52 | 1.17 |
| year | 2015 | 56 | -3.66 | -0.59 | 0.83 |
| year | 2016 | 58 | -1.84 | -0.53 | 0.82 |
| year | 2017 | 50 | -6.43 | -1.11 | 0.67 |
| year | 2018 | 101 | 5.57 | 0.49 | 1.14 |
| year | 2019 | 92 | -6.41 | -1.06 | 0.75 |
| year | 2020 | 37 | 1.20 | 0.04 | 1.02 |
| year | 2021 | 71 | 11.46 | 0.64 | 1.20 |
| year | 2022 | 113 | 0.82 | 0.04 | 1.01 |
| year | 2023 | 141 | 0.02 | 0.00 | 1.00 |
| year | 2024 | 137 | 12.90 | 0.77 | 1.19 |
| year | 2025 | 69 | -27.92 | -0.97 | 0.74 |
| direction | long | 819 | 1.61 | 0.36 | 1.04 |
| direction | short | 297 | -5.16 | -0.54 | 0.91 |

## Walk-forward folds
| fold | train | test | action | pick | train t | val $/trade | test trades | test net |
|---|---|---|---|---|---|---|---|---|
| 0 | 2010-06-08..2012-05-17 | 2012-11-12..2013-05-14 | traded | `{"n": 20, "entry": "10:30", "confirm": "none", "stop_sig": 0.7, "trail": "r1"}` | 0.64 | 1.06 | 126 | -463.14 |
| 1 | 2010-12-01..2012-11-09 | 2013-05-15..2013-11-11 | stand aside (failed validation) | `{"n": 20, "entry": "10:00", "confirm": "agree", "stop_sig": 0.7, "trail": "r1"}` | 1.65 | -2.51 |  | n/a |
| 2 | 2011-05-30..2013-05-14 | 2013-11-12..2014-05-14 | stand aside (failed validation) | `{"n": 20, "entry": "10:30", "confirm": "agree", "stop_sig": 0.35, "trail": "none"}` | 1.51 | -0.08 |  | n/a |
| 3 | 2011-11-22..2013-11-11 | 2014-05-15..2014-11-13 | traded | `{"n": 20, "entry": "10:30", "confirm": "agree", "stop_sig": 0.35, "trail": "none"}` | 1.19 | 3.52 | 65 | 118.50 |
| 4 | 2012-05-18..2014-05-14 | 2014-11-14..2015-05-13 | stand aside (failed validation) | `{"n": 20, "entry": "10:00", "confirm": "agree", "stop_sig": 0.7, "trail": "r1"}` | 1.24 | -1.42 |  | n/a |
| 5 | 2012-11-12..2014-11-13 | 2015-05-14..2015-11-05 | traded | `{"n": 120, "entry": "10:30", "confirm": "agree", "stop_sig": 0.35, "trail": "none"}` | 0.67 | 2.28 | 56 | -204.70 |
| 6 | 2013-05-15..2015-05-13 | 2015-11-06..2016-05-04 | stand aside (failed validation) | `{"n": 120, "entry": "10:30", "confirm": "agree", "stop_sig": 0.35, "trail": "none"}` | 0.92 | -3.66 |  | n/a |
| 7 | 2013-11-12..2015-11-05 | 2016-05-05..2016-10-27 | traded | `{"n": 120, "entry": "10:30", "confirm": "agree", "stop_sig": 0.35, "trail": "r1"}` | 0.83 | 3.05 | 58 | -106.57 |
| 8 | 2014-05-15..2016-05-04 | 2016-10-28..2017-04-26 | stand aside (failed validation) | `{"n": 120, "entry": "10:30", "confirm": "agree", "stop_sig": 0.35, "trail": "r1"}` | 0.94 | -1.84 |  | n/a |
| 9 | 2014-11-14..2016-10-27 | 2017-04-27..2017-10-19 | stand aside (failed validation) | `{"n": 120, "entry": "10:30", "confirm": "agree", "stop_sig": 0.35, "trail": "r1"}` | 0.41 | -1.99 |  | n/a |
| 10 | 2015-05-14..2017-04-26 | 2017-10-20..2018-04-18 | traded | `{"n": 120, "entry": "10:30", "confirm": "none", "stop_sig": 0.7, "trail": "none"}` | 0.24 | 6.75 | 126 | -126.20 |
| 11 | 2015-11-06..2017-10-19 | 2018-04-19..2018-10-10 | stand aside (failed validation) | `{"n": 120, "entry": "10:30", "confirm": "agree", "stop_sig": 0.35, "trail": "none"}` | 1.05 | -4.53 |  | n/a |
| 12 | 2016-05-05..2018-04-18 | 2018-10-11..2019-04-08 | traded | `{"n": 120, "entry": "10:00", "confirm": "agree", "stop_sig": 0.35, "trail": "r1"}` | 0.84 | 6.48 | 55 | 94.46 |
| 13 | 2016-10-28..2018-10-10 | 2019-04-09..2019-10-02 | traded | `{"n": 120, "entry": "10:00", "confirm": "agree", "stop_sig": 0.35, "trail": "r1"}` | 1.32 | 1.72 | 62 | -316.32 |
| 14 | 2017-04-27..2019-04-08 | 2019-10-03..2020-03-30 | stand aside (failed validation) | `{"n": 60, "entry": "10:00", "confirm": "agree", "stop_sig": 0.35, "trail": "r1"}` | 2.12 | -8.74 |  | n/a |
| 15 | 2017-10-20..2019-10-02 | 2020-03-31..2020-09-23 | stand aside (failed validation) | `{"n": 20, "entry": "10:00", "confirm": "agree", "stop_sig": 0.7, "trail": "none"}` | 1.46 | -34.97 |  | n/a |
| 16 | 2018-04-19..2020-03-30 | 2020-09-24..2021-03-22 | traded | `{"n": 60, "entry": "10:00", "confirm": "agree", "stop_sig": 0.7, "trail": "r1"}` | 0.68 | 11.60 | 66 | 726.93 |
| 17 | 2018-10-11..2020-09-23 | 2021-03-23..2021-09-14 | stand aside (failed validation) | `{"n": 20, "entry": "10:30", "confirm": "agree", "stop_sig": 0.7, "trail": "r1"}` | 0.99 | -30.84 |  | n/a |
| 18 | 2019-04-09..2021-03-22 | 2021-09-15..2022-03-10 | traded | `{"n": 120, "entry": "10:30", "confirm": "agree", "stop_sig": 0.35, "trail": "r1"}` | 0.36 | 11.12 | 72 | 130.87 |
| 19 | 2019-10-03..2021-09-14 | 2022-03-11..2022-09-05 | stand aside (failed validation) | `{"n": 60, "entry": "10:00", "confirm": "agree", "stop_sig": 0.7, "trail": "none"}` | 1.49 | -25.80 |  | n/a |
| 20 | 2020-03-31..2022-03-10 | 2022-09-06..2023-03-02 | traded | `{"n": 20, "entry": "10:30", "confirm": "none", "stop_sig": 0.35, "trail": "none"}` | 1.76 | 18.03 | 126 | -176.20 |
| 21 | 2020-09-24..2022-09-05 | 2023-03-03..2023-08-25 | traded | `{"n": 20, "entry": "10:30", "confirm": "agree", "stop_sig": 0.35, "trail": "none"}` | 1.54 | 19.00 | 55 | 468.00 |
| 22 | 2021-03-23..2023-03-02 | 2023-08-28..2024-02-21 | traded | `{"n": 20, "entry": "10:30", "confirm": "agree", "stop_sig": 0.35, "trail": "none"}` | 2.17 | 8.51 | 62 | 458.60 |
| 23 | 2021-09-15..2023-08-25 | 2024-02-22..2024-08-16 | traded | `{"n": 20, "entry": "10:30", "confirm": "agree", "stop_sig": 0.35, "trail": "r1"}` | 2.00 | 5.86 | 63 | 1,803.30 |
| 24 | 2022-03-11..2024-02-21 | 2024-08-19..2025-02-12 | traded | `{"n": 120, "entry": "10:30", "confirm": "agree", "stop_sig": 0.7, "trail": "r1"}` | 2.45 | 65.49 | 70 | 23.04 |
| 25 | 2022-09-06..2024-08-16 | 2025-02-13..2025-08-08 | traded | `{"n": 120, "entry": "10:30", "confirm": "agree", "stop_sig": 0.7, "trail": "r1"}` | 3.16 | 0.33 | 54 | -2,641.48 |

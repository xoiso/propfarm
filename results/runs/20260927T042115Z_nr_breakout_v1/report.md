# nr_breakout@v1: **FAIL**

_Run 20260927T042115Z_nr_breakout_v1 | code 0af24bb29a5c3b0b | data db95f4d5db35e3eb | research ['2010-06-08', '2025-08-28'] | vault from 2025-09-01_

## Hypothesis
Opening-range breakout after volatility compression (Crabel 1990, 'Day Trading with Short Term Price Patterns and Opening Range Breakout'). Hypothesis: volatility clusters and mean-reverts; after an unusually narrow session (the narrowest cash-session range of the last n, optionally also an inside day) the next session tends to expand, and the first break of its opening range catches the expansion. Unlike plain ORB (failed 2026-09-26), it trades only after compression - fewer trades, bigger moves. Rules: only FULL cash sessions count (a 09:30 open and a 16:00 bar - holiday half-days and Globex-only days are skipped). The last full session before today had the smallest 09:30-16:00 range of the last n full sessions (NR4 / NR7); inside = it also lay within the range of the full session before it. Opening range = 09:30 to 09:30 + or_min. Only the session right after the narrow one is traded (one flag never qualifies several days, e.g. across a holiday stretch). Stop orders 1 tick beyond each side, live until 12:00, ONE trade per day (the first side to trigger cancels the other); stop 1 tick beyond the other side; exit 15:55, optional trailing stop at the initial risk (trail = r1).

## Why it FAILED
- prop hard constraint lucid_pro_50k: max loss hit intraday in eval #3 on 2025-05-12 (after 2 passed eval(s))
- prop hard constraint lucid_pro_50k_owner: max loss hit intraday in eval #3 on 2025-05-12 (after 2 passed eval(s))

## Stitched walk-forward TEST (the only evidence that counts)
- trades 416 | win rate 44% | expectancy $11.48 | t 1.44 | PF 1.24
- gross $6,041.50 | costs $1,265.20 | NET $4,776.30
- cost stress x1.5: $9.96/trade
- folds: 26 total, 15 traded, 60% of traded profitable

## Prop-firm hard constraints (consecutive evals over the whole test; any breach = FAIL)
- lucid_pro_50k: BREACHED max loss hit intraday in eval #3 on 2025-05-12 | evals passed 2 of 3 started | median days to pass 1454
- lucid_pro_50k_owner: BREACHED max loss hit intraday in eval #3 on 2025-05-12 | evals passed 2 of 3 started | median days to pass 1454

## Eval readout (INFORMATION ONLY - economics; the verdict uses the hard constraint above)
- lucid_pro_50k: buying one eval after another through the test: 2 passed, 1 failed (median 1454 trading days to pass) | starting on every 5th test day: pass 79% (median 1,138.50 trading days), fail 19%
- lucid_pro_50k_owner: buying one eval after another through the test: 2 passed, 1 failed (median 1454 trading days to pass) | starting on every 5th test day: pass 79% (median 1,138.50 trading days), fail 19%

## Null tests (share of random alternatives beaten)
- day_shuffle: 98%
- random_direction: 97%
- time_shift: 100%

## Robustness and multiple testing
- one-step parameter perturbations profitable in test: 64%
- deflated Sharpe vs 14 family evaluations ever run: 0.38
- PBO over the full grid (research period): 0.53
- ledger before this run: 1589 trials, 13 family evaluations

## Ablations (component removed -> test expectancy)
- without compression_filter: $3.29/trade (1785 trades, 15 folds) vs $11.48 with it
- without trailing_stop: $25.14/trade (291 trades, 11 folds) vs $11.48 with it

## Regimes (stitched test)
| dimension | regime | trades | $/trade | t | PF |
|---|---|---|---|---|---|
| volatility | high | 175 | -0.87 | -0.06 | 0.99 |
| volatility | low | 138 | 15.68 | 1.34 | 1.44 |
| volatility | mid | 103 | 26.84 | 1.95 | 1.75 |
| trend_20d | down | 28 | -17.11 | -0.45 | 0.80 |
| trend_20d | range | 274 | 20.78 | 1.97 | 1.43 |
| trend_20d | up | 114 | -3.84 | -0.36 | 0.90 |
| session | ny | 416 | 11.48 | 1.44 | 1.24 |
| weekday | Friday | 62 | -2.94 | -0.14 | 0.94 |
| weekday | Monday | 95 | -9.24 | -0.60 | 0.82 |
| weekday | Thursday | 67 | -0.21 | -0.01 | 1.00 |
| weekday | Tuesday | 102 | 38.29 | 2.14 | 1.86 |
| weekday | Wednesday | 90 | 21.61 | 1.25 | 1.47 |
| year | 2012 | 6 | 2.30 | 0.50 | 1.71 |
| year | 2013 | 15 | -3.13 | -1.10 | 0.52 |
| year | 2016 | 21 | -4.46 | -0.63 | 0.70 |
| year | 2017 | 29 | -10.22 | -1.30 | 0.53 |
| year | 2018 | 44 | 15.48 | 1.00 | 1.50 |
| year | 2019 | 59 | 4.74 | 0.46 | 1.17 |
| year | 2020 | 16 | -27.57 | -0.71 | 0.59 |
| year | 2021 | 13 | 47.26 | 1.16 | 2.31 |
| year | 2022 | 51 | 80.71 | 2.36 | 2.46 |
| year | 2023 | 60 | 20.42 | 1.04 | 1.49 |
| year | 2024 | 57 | 8.87 | 0.37 | 1.14 |
| year | 2025 | 45 | -39.60 | -1.05 | 0.67 |
| direction | long | 218 | 2.17 | 0.24 | 1.05 |
| direction | short | 198 | 21.73 | 1.61 | 1.43 |

## Walk-forward folds
| fold | train | test | action | pick | train t | val $/trade | test trades | test net |
|---|---|---|---|---|---|---|---|---|
| 0 | 2010-06-08..2012-05-17 | 2012-11-12..2013-05-14 | traded | `{"n": 7, "inside": false, "or_min": 5, "trail": "r1"}` | -0.46 | 2.13 | 21 | -33.20 |
| 1 | 2010-12-01..2012-11-09 | 2013-05-15..2013-11-11 | stand aside (failed validation) | `{"n": 4, "inside": false, "or_min": 30, "trail": "r1"}` | 0.23 | -6.23 |  | n/a |
| 2 | 2011-05-30..2013-05-14 | 2013-11-12..2014-05-14 | stand aside (failed validation) | `{"n": 7, "inside": false, "or_min": 5, "trail": "r1"}` | 0.25 | -3.20 |  | n/a |
| 3 | 2011-11-22..2013-11-11 | 2014-05-15..2014-11-13 | stand aside (failed validation) | `{"n": 4, "inside": false, "or_min": 15, "trail": "r1"}` | 0.06 | -0.97 |  | n/a |
| 4 | 2012-05-18..2014-05-14 | 2014-11-14..2015-05-13 | stand aside (failed validation) | `{"n": 7, "inside": false, "or_min": 15, "trail": "r1"}` | 0.77 | -2.85 |  | n/a |
| 5 | 2012-11-12..2014-11-13 | 2015-05-14..2015-11-05 | stand aside (failed validation) | `{"n": 4, "inside": false, "or_min": 5, "trail": "none"}` | 0.04 | -7.78 |  | n/a |
| 6 | 2013-05-15..2015-05-13 | 2015-11-06..2016-05-04 | stand aside (failed validation) | `{"n": 4, "inside": false, "or_min": 30, "trail": "r1"}` | -0.12 | -11.96 |  | n/a |
| 7 | 2013-11-12..2015-11-05 | 2016-05-05..2016-10-27 | traded | `{"n": 7, "inside": false, "or_min": 30, "trail": "r1"}` | -0.53 | 6.51 | 21 | -93.70 |
| 8 | 2014-05-15..2016-05-04 | 2016-10-28..2017-04-26 | stand aside (failed validation) | `{"n": 7, "inside": false, "or_min": 30, "trail": "r1"}` | -0.23 | -4.46 |  | n/a |
| 9 | 2014-11-14..2016-10-27 | 2017-04-27..2017-10-19 | traded | `{"n": 4, "inside": false, "or_min": 30, "trail": "none"}` | -0.14 | 1.32 | 29 | -296.30 |
| 10 | 2015-05-14..2017-04-26 | 2017-10-20..2018-04-18 | stand aside (failed validation) | `{"n": 4, "inside": false, "or_min": 30, "trail": "none"}` | 0.03 | -10.22 |  | n/a |
| 11 | 2015-11-06..2017-10-19 | 2018-04-19..2018-10-10 | traded | `{"n": 4, "inside": false, "or_min": 30, "trail": "none"}` | 0.58 | 39.80 | 31 | 555.80 |
| 12 | 2016-05-05..2018-04-18 | 2018-10-11..2019-04-08 | traded | `{"n": 4, "inside": false, "or_min": 30, "trail": "none"}` | 1.62 | 17.93 | 31 | 300.30 |
| 13 | 2016-10-28..2018-10-10 | 2019-04-09..2019-10-02 | traded | `{"n": 4, "inside": false, "or_min": 30, "trail": "r1"}` | 2.31 | 11.85 | 27 | 241.60 |
| 14 | 2017-04-27..2019-04-08 | 2019-10-03..2020-03-30 | traded | `{"n": 4, "inside": false, "or_min": 30, "trail": "r1"}` | 2.47 | 8.95 | 30 | -578.00 |
| 15 | 2017-10-20..2019-10-02 | 2020-03-31..2020-09-23 | stand aside (failed validation) | `{"n": 4, "inside": false, "or_min": 30, "trail": "r1"}` | 2.52 | -19.27 |  | n/a |
| 16 | 2018-04-19..2020-03-30 | 2020-09-24..2021-03-22 | stand aside (failed validation) | `{"n": 4, "inside": false, "or_min": 15, "trail": "r1"}` | 1.22 | -3.00 |  | n/a |
| 17 | 2018-10-11..2020-09-23 | 2021-03-23..2021-09-14 | stand aside (failed validation) | `{"n": 7, "inside": false, "or_min": 15, "trail": "none"}` | 1.36 | -37.76 |  | n/a |
| 18 | 2019-04-09..2021-03-22 | 2021-09-15..2022-03-10 | traded | `{"n": 7, "inside": false, "or_min": 15, "trail": "r1"}` | 1.07 | 26.58 | 21 | 1,149.30 |
| 19 | 2019-10-03..2021-09-14 | 2022-03-11..2022-09-05 | traded | `{"n": 4, "inside": false, "or_min": 15, "trail": "r1"}` | 1.66 | 42.63 | 30 | 2,357.00 |
| 20 | 2020-03-31..2022-03-10 | 2022-09-06..2023-03-02 | traded | `{"n": 4, "inside": false, "or_min": 15, "trail": "r1"}` | 2.23 | 78.57 | 22 | 894.60 |
| 21 | 2020-09-24..2022-09-05 | 2023-03-03..2023-08-25 | traded | `{"n": 4, "inside": false, "or_min": 15, "trail": "r1"}` | 3.05 | 40.66 | 29 | 703.20 |
| 22 | 2021-03-23..2023-03-02 | 2023-08-28..2024-02-21 | traded | `{"n": 4, "inside": false, "or_min": 15, "trail": "r1"}` | 3.05 | 24.25 | 27 | 1,193.60 |
| 23 | 2021-09-15..2023-08-25 | 2024-02-22..2024-08-16 | traded | `{"n": 4, "inside": false, "or_min": 15, "trail": "r1"}` | 2.46 | 44.21 | 30 | 141.50 |
| 24 | 2022-03-11..2024-02-21 | 2024-08-19..2025-02-12 | traded | `{"n": 4, "inside": false, "or_min": 30, "trail": "r1"}` | 2.70 | 23.38 | 33 | -16.60 |
| 25 | 2022-09-06..2024-08-16 | 2025-02-13..2025-08-08 | traded | `{"n": 4, "inside": false, "or_min": 30, "trail": "none"}` | 2.71 | 7.00 | 34 | -1,742.80 |

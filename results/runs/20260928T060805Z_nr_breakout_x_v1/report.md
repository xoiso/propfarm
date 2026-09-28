# nr_breakout_x@v1: **FAIL**

_Run 20260928T060805Z_nr_breakout_x_v1 | code c474850a1c5a01d0 | data 6e1877dd850847a9 | research ['2010-06-08', '2025-08-28'] | vault from 2025-09-01_

## Hypothesis
REPLICATION (batch 6, frozen 2026-09-27 before any ES or RTY data existed here) of nr_breakout@v1 on other equity-index futures - identical rule code, grid and ablations; nothing re-tuned. A real effect should appear beyond NQ; one that lives only in NQ is likely noise. Candidate rule fixed now: PASS under kill criteria v5 on one market AND positive stitched-test net expectancy on the other. Tick note: rules round prices to 0.25 (the NQ/ES tick); RTY ticks 0.10, so RTY levels sit on a 0.25 grid (<= 0.15 pt off). Original hypothesis: Opening-range breakout after volatility compression (Crabel 1990, 'Day Trading with Short Term Price Patterns and Opening Range Breakout'). Hypothesis: volatility clusters and mean-reverts; after an unusually narrow session (the narrowest cash-session range of the last n, optionally also an inside day) the next session tends to expand, and the first break of its opening range catches the expansion. Unlike plain ORB (failed 2026-09-26), it trades only after compression - fewer trades, bigger moves. Rules: only FULL cash sessions count (a 09:30 open and a 16:00 bar - holiday half-days and Globex-only days are skipped). The last full session before today had the smallest 09:30-16:00 range of the last n full sessions (NR4 / NR7); inside = it also lay within the range of the full session before it. Opening range = 09:30 to 09:30 + or_min. Only the session right after the narrow one is traded (one flag never qualifies several days, e.g. across a holiday stretch). Stop orders 1 tick beyond each side, live until 12:00, ONE trade per day (the first side to trigger cancels the other); stop 1 tick beyond the other side; exit 15:55, optional trailing stop at the initial risk (trail = r1).

## Why it FAILED
- stitched test expectancy $-9.17/trade is not positive after costs
- stitched test t-stat -1.26 < 1.0
- loses money at 1.5x costs ($-11.65/trade)
- null test 'day_shuffle': beats only 10% of random alternatives
- null test 'random_direction': beats only 14% of random alternatives
- null test 'time_shift': beats only 87% of random alternatives
- only 44% of traded walk-forward folds profitable
- catastrophic regime direction=short: 94 trades, t -2.01

## Stitched walk-forward TEST (the only evidence that counts)
- trades 223 | win rate 36% | expectancy $-9.17 | t -1.26 | PF 0.80
- gross $-941.25 | costs $1,104.10 | NET $-2,045.35
- cost stress x1.5: $-11.65/trade
- folds: 26 total, 9 traded, 44% of traded profitable

## Back-to-back evals at 1 micro (INFORMATION under kill criteria v4 - a breach fails that eval only)
- lucid_pro_50k: BREACHED max loss hit intraday in eval #1 on 2024-09-17 | evals passed 0 of 1 started
- lucid_pro_50k_owner: BREACHED max loss hit intraday in eval #1 on 2024-09-17 | evals passed 0 of 1 started

## Eval readout (INFORMATION ONLY - economics; the verdict uses the hard constraint above)
- lucid_pro_50k: buying one eval after another through the test: 0 passed, 1 failed | starting on every 5th test day: pass 0% (median n/a trading days), fail 57%
- lucid_pro_50k_owner: buying one eval after another through the test: 0 passed, 1 failed | starting on every 5th test day: pass 0% (median n/a trading days), fail 57%

## Lucid eval gate: evals started every few test days, each must pass within the horizon (verdict under v4, information under v5)
- lucid_pro_50k: best size 30 micros -> pass 16%, fail 82%, median 10 trading days to pass (215 evals)
- lucid_pro_50k_owner: best size 8 micros -> pass 1%, fail 67%, median 34 trading days to pass (215 evals)

## Lucid money gate (v5, the verdict): expected $ per eval bought, bootstrapping the test days
- lucid_pro_50k: best size 10 micros (asap payouts) -> expected $-144.27 per eval (fee list), pass 20%
- lucid_pro_50k_owner: best size 6 micros (asap payouts) -> expected $-161.76 per eval (fee list), pass 13%

## Null tests (share of random alternatives beaten)
- day_shuffle: 10%
- random_direction: 14%
- time_shift: 87%

## Robustness and multiple testing
- one-step parameter perturbations profitable in test: 50%
- deflated Sharpe vs 24 family evaluations ever run: 0.00
- PBO over the full grid (research period): 0.44
- ledger before this run: 2693 trials, 23 family evaluations

## Ablations (component removed -> test expectancy)
- without compression_filter: $-5.23/trade (1071 trades, 9 folds) vs $-9.17 with it
- without trailing_stop: $-27.75/trade (38 trades, 2 folds) vs $-9.17 with it

## Regimes (stitched test)
| dimension | regime | trades | $/trade | t | PF |
|---|---|---|---|---|---|
| volatility | high | 79 | -28.85 | -1.88 | 0.58 |
| volatility | low | 87 | -1.80 | -0.20 | 0.94 |
| volatility | mid | 57 | 6.85 | 0.52 | 1.20 |
| trend_20d | down | 18 | -65.80 | -1.36 | 0.44 |
| trend_20d | range | 125 | -5.02 | -0.52 | 0.89 |
| trend_20d | up | 80 | -2.92 | -0.35 | 0.91 |
| session | ny | 223 | -9.17 | -1.26 | 0.80 |
| weekday | Friday | 34 | -7.44 | -0.33 | 0.86 |
| weekday | Monday | 42 | -21.25 | -1.92 | 0.47 |
| weekday | Thursday | 46 | -24.77 | -1.71 | 0.52 |
| weekday | Tuesday | 50 | 13.95 | 0.92 | 1.40 |
| weekday | Wednesday | 51 | -8.98 | -0.50 | 0.82 |
| year | 2018 | 5 | 29.30 | 1.02 | 4.11 |
| year | 2019 | 16 | -8.81 | -0.94 | 0.55 |
| year | 2020 | 29 | -49.85 | -1.88 | 0.34 |
| year | 2021 | 8 | 6.74 | 0.25 | 1.28 |
| year | 2022 | 21 | 2.17 | 0.09 | 1.05 |
| year | 2023 | 50 | 1.15 | 0.08 | 1.03 |
| year | 2024 | 54 | -6.70 | -0.56 | 0.83 |
| year | 2025 | 40 | -10.01 | -0.46 | 0.83 |
| direction | long | 129 | -0.29 | -0.03 | 0.99 |
| direction | short | 94 | -21.37 | -2.01 | 0.59 |

## Walk-forward folds
| fold | train | test | action | pick | train t | val $/trade | test trades | test net |
|---|---|---|---|---|---|---|---|---|
| 0 | 2010-06-08..2012-05-17 | 2012-11-12..2013-05-14 | stand aside (failed validation) | `{"n": 7, "inside": false, "or_min": 30, "trail": "r1"}` | -0.32 | -4.40 |  | n/a |
| 1 | 2010-12-01..2012-11-09 | 2013-05-15..2013-11-11 | stand aside (failed validation) | `{"n": 7, "inside": false, "or_min": 30, "trail": "r1"}` | -0.14 | -12.73 |  | n/a |
| 2 | 2011-05-30..2013-05-14 | 2013-11-12..2014-05-14 | stand aside (failed validation) | `{"n": 7, "inside": false, "or_min": 30, "trail": "r1"}` | -0.67 | -13.85 |  | n/a |
| 3 | 2011-11-22..2013-11-11 | 2014-05-15..2014-11-13 | stand aside (failed validation) | `{"n": 7, "inside": false, "or_min": 30, "trail": "r1"}` | -1.84 | -11.90 |  | n/a |
| 4 | 2012-05-18..2014-05-14 | 2014-11-14..2015-05-13 | stand aside (failed validation) | `{"n": 4, "inside": false, "or_min": 15, "trail": "none"}` | -2.85 | -5.49 |  | n/a |
| 5 | 2012-11-12..2014-11-13 | 2015-05-14..2015-11-05 | stand aside (failed validation) | `{"n": 4, "inside": false, "or_min": 5, "trail": "none"}` | -2.67 | -7.36 |  | n/a |
| 6 | 2013-05-15..2015-05-13 | 2015-11-06..2016-05-04 | stand aside (failed validation) | `{"n": 4, "inside": false, "or_min": 5, "trail": "none"}` | -1.94 | -4.72 |  | n/a |
| 7 | 2013-11-12..2015-11-05 | 2016-05-05..2016-10-27 | stand aside (failed validation) | `{"n": 4, "inside": false, "or_min": 5, "trail": "none"}` | -1.62 | -12.91 |  | n/a |
| 8 | 2014-05-15..2016-05-04 | 2016-10-28..2017-04-26 | stand aside (failed validation) | `{"n": 4, "inside": false, "or_min": 30, "trail": "r1"}` | -2.15 | -6.76 |  | n/a |
| 9 | 2014-11-14..2016-10-27 | 2017-04-27..2017-10-19 | stand aside (failed validation) | `{"n": 7, "inside": false, "or_min": 5, "trail": "none"}` | -2.04 | -9.90 |  | n/a |
| 10 | 2015-05-14..2017-04-26 | 2017-10-20..2018-04-18 | stand aside (failed validation) | `{"n": 7, "inside": false, "or_min": 5, "trail": "none"}` | -1.61 | -9.59 |  | n/a |
| 11 | 2015-11-06..2017-10-19 | 2018-04-19..2018-10-10 | traded | `{"n": 4, "inside": true, "or_min": 15, "trail": "r1"}` | -1.68 | 27.18 | 5 | 146.50 |
| 12 | 2016-05-05..2018-04-18 | 2018-10-11..2019-04-08 | stand aside (failed validation) | `{"n": 7, "inside": false, "or_min": 30, "trail": "none"}` | 0.72 | -10.54 |  | n/a |
| 13 | 2016-10-28..2018-10-10 | 2019-04-09..2019-10-02 | stand aside (failed validation) | `{"n": 4, "inside": false, "or_min": 30, "trail": "r1"}` | 1.26 | -6.36 |  | n/a |
| 14 | 2017-04-27..2019-04-08 | 2019-10-03..2020-03-30 | traded | `{"n": 4, "inside": false, "or_min": 30, "trail": "none"}` | 1.11 | 5.84 | 33 | -1,229.85 |
| 15 | 2017-10-20..2019-10-02 | 2020-03-31..2020-09-23 | stand aside (failed validation) | `{"n": 4, "inside": false, "or_min": 30, "trail": "none"}` | 1.85 | -37.27 |  | n/a |
| 16 | 2018-04-19..2020-03-30 | 2020-09-24..2021-03-22 | traded | `{"n": 7, "inside": false, "or_min": 5, "trail": "none"}` | -0.08 | 2.79 | 20 | -302.75 |
| 17 | 2018-10-11..2020-09-23 | 2021-03-23..2021-09-14 | stand aside (failed validation) | `{"n": 7, "inside": false, "or_min": 5, "trail": "none"}` | 0.44 | -15.14 |  | n/a |
| 18 | 2019-04-09..2021-03-22 | 2021-09-15..2022-03-10 | stand aside (failed validation) | `{"n": 7, "inside": false, "or_min": 5, "trail": "none"}` | -0.18 | -5.52 |  | n/a |
| 19 | 2019-10-03..2021-09-14 | 2022-03-11..2022-09-05 | traded | `{"n": 7, "inside": false, "or_min": 5, "trail": "none"}` | -0.16 | 6.48 | 21 | 45.55 |
| 20 | 2020-03-31..2022-03-10 | 2022-09-06..2023-03-02 | stand aside (failed validation) | `{"n": 7, "inside": false, "or_min": 5, "trail": "r1"}` | 0.66 | -4.62 |  | n/a |
| 21 | 2020-09-24..2022-09-05 | 2023-03-03..2023-08-25 | traded | `{"n": 4, "inside": false, "or_min": 15, "trail": "none"}` | 1.29 | 54.98 | 35 | -153.25 |
| 22 | 2021-03-23..2023-03-02 | 2023-08-28..2024-02-21 | traded | `{"n": 7, "inside": false, "or_min": 30, "trail": "none"}` | 1.73 | 35.99 | 21 | 294.30 |
| 23 | 2021-09-15..2023-08-25 | 2024-02-22..2024-08-16 | traded | `{"n": 7, "inside": false, "or_min": 30, "trail": "none"}` | 2.25 | 14.01 | 22 | -368.65 |
| 24 | 2022-03-11..2024-02-21 | 2024-08-19..2025-02-12 | traded | `{"n": 4, "inside": false, "or_min": 30, "trail": "none"}` | 2.97 | 20.16 | 33 | 77.65 |
| 25 | 2022-09-06..2024-08-16 | 2025-02-13..2025-08-08 | traded | `{"n": 4, "inside": false, "or_min": 30, "trail": "r1"}` | 2.57 | 6.03 | 33 | -554.85 |

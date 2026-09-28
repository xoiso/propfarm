# nr_breakout_x@v1: **FAIL**

_Run 20260928T060151Z_nr_breakout_x_v1 | code c474850a1c5a01d0 | data 90aa78d913f0a729 | research ['2017-07-11', '2025-08-28'] | vault from 2025-09-01_

## Hypothesis
REPLICATION (batch 6, frozen 2026-09-27 before any ES or RTY data existed here) of nr_breakout@v1 on other equity-index futures - identical rule code, grid and ablations; nothing re-tuned. A real effect should appear beyond NQ; one that lives only in NQ is likely noise. Candidate rule fixed now: PASS under kill criteria v5 on one market AND positive stitched-test net expectancy on the other. Tick note: rules round prices to 0.25 (the NQ/ES tick); RTY ticks 0.10, so RTY levels sit on a 0.25 grid (<= 0.15 pt off). Original hypothesis: Opening-range breakout after volatility compression (Crabel 1990, 'Day Trading with Short Term Price Patterns and Opening Range Breakout'). Hypothesis: volatility clusters and mean-reverts; after an unusually narrow session (the narrowest cash-session range of the last n, optionally also an inside day) the next session tends to expand, and the first break of its opening range catches the expansion. Unlike plain ORB (failed 2026-09-26), it trades only after compression - fewer trades, bigger moves. Rules: only FULL cash sessions count (a 09:30 open and a 16:00 bar - holiday half-days and Globex-only days are skipped). The last full session before today had the smallest 09:30-16:00 range of the last n full sessions (NR4 / NR7); inside = it also lay within the range of the full session before it. Opening range = 09:30 to 09:30 + or_min. Only the session right after the narrow one is traded (one flag never qualifies several days, e.g. across a holiday stretch). Stop orders 1 tick beyond each side, live until 12:00, ONE trade per day (the first side to trigger cancels the other); stop 1 tick beyond the other side; exit 15:55, optional trailing stop at the initial risk (trail = r1).

## Why it FAILED
- stitched test expectancy $-4.99/trade is not positive after costs
- stitched test t-stat -1.22 < 1.0
- loses money at 1.5x costs ($-6.82/trade)
- null test 'day_shuffle': beats only 29% of random alternatives
- null test 'random_direction': beats only 27% of random alternatives
- null test 'time_shift': beats only 74% of random alternatives
- parameter spike: only 33% of one-step perturbations profitable in test
- catastrophic regime weekday=Monday: 43 trades, t -2.51

## Stitched walk-forward TEST (the only evidence that counts)
- trades 185 | win rate 36% | expectancy $-4.99 | t -1.22 | PF 0.78
- gross $-246.25 | costs $677.50 | NET $-923.75
- cost stress x1.5: $-6.82/trade
- folds: 12 total, 6 traded, 50% of traded profitable

## Back-to-back evals at 1 micro (INFORMATION under kill criteria v4 - a breach fails that eval only)
- lucid_pro_50k: no breach | evals passed 0 of 1 started
- lucid_pro_50k_owner: no breach | evals passed 0 of 1 started

## Eval readout (INFORMATION ONLY - economics; the verdict uses the hard constraint above)
- lucid_pro_50k: buying one eval after another through the test: 0 passed, 0 failed | starting on every 5th test day: pass 0% (median n/a trading days), fail 0%
- lucid_pro_50k_owner: buying one eval after another through the test: 0 passed, 0 failed | starting on every 5th test day: pass 0% (median n/a trading days), fail 0%

## Lucid eval gate: evals started every few test days, each must pass within the horizon (verdict under v4, information under v5)
- lucid_pro_50k: best size 25 micros -> pass 16%, fail 84%, median 17 trading days to pass (140 evals)
- lucid_pro_50k_owner: best size 6 micros -> pass 7%, fail 17%, median 38 trading days to pass (140 evals)

## Lucid money gate (v5, the verdict): expected $ per eval bought, bootstrapping the test days
- lucid_pro_50k: best size 10 micros (asap payouts) -> expected $-171.22 per eval (fee list), pass 15%
- lucid_pro_50k_owner: best size 15 micros (asap payouts) -> expected $-179.15 per eval (fee list), pass 9%

## Null tests (share of random alternatives beaten)
- day_shuffle: 29%
- random_direction: 27%
- time_shift: 74%

## Robustness and multiple testing
- one-step parameter perturbations profitable in test: 33%
- deflated Sharpe vs 21 family evaluations ever run: 0.00
- PBO over the full grid (research period): 0.63
- ledger before this run: 1754 trials, 20 family evaluations

## Ablations (component removed -> test expectancy)
- without compression_filter: $-8.53/trade (715 trades, 6 folds) vs $-4.99 with it
- without trailing_stop: $-13.69/trade (185 trades, 6 folds) vs $-4.99 with it

## Regimes (stitched test)
| dimension | regime | trades | $/trade | t | PF |
|---|---|---|---|---|---|
| volatility | high | 77 | -9.29 | -1.23 | 0.67 |
| volatility | low | 67 | -0.63 | -0.12 | 0.96 |
| volatility | mid | 41 | -4.06 | -0.47 | 0.81 |
| trend_20d | down | 21 | -17.10 | -0.96 | 0.52 |
| trend_20d | range | 137 | -3.47 | -0.77 | 0.83 |
| trend_20d | up | 27 | -3.32 | -0.38 | 0.84 |
| session | ny | 185 | -4.99 | -1.22 | 0.78 |
| weekday | Friday | 25 | 5.55 | 0.40 | 1.27 |
| weekday | Monday | 43 | -18.87 | -2.51 | 0.35 |
| weekday | Thursday | 35 | 5.97 | 0.54 | 1.31 |
| weekday | Tuesday | 37 | -1.72 | -0.22 | 0.91 |
| weekday | Wednesday | 45 | -8.81 | -1.20 | 0.62 |
| year | 2019 | 3 | -20.28 | -2.91 | 0.00 |
| year | 2020 | 26 | -32.30 | -2.45 | 0.25 |
| year | 2021 | 39 | -0.85 | -0.11 | 0.96 |
| year | 2022 | 34 | 11.95 | 0.98 | 1.61 |
| year | 2023 | 32 | -3.48 | -0.34 | 0.82 |
| year | 2024 | 51 | -5.59 | -1.04 | 0.69 |
| direction | long | 74 | -4.62 | -0.64 | 0.80 |
| direction | short | 111 | -5.25 | -1.07 | 0.76 |

## Walk-forward folds
| fold | train | test | action | pick | train t | val $/trade | test trades | test net |
|---|---|---|---|---|---|---|---|---|
| 0 | 2017-07-11..2019-06-24 | 2019-12-18..2020-06-15 | traded | `{"n": 4, "inside": false, "or_min": 30, "trail": "r1"}` | 1.12 | 13.98 | 29 | -900.55 |
| 1 | 2018-01-05..2019-12-17 | 2020-06-16..2020-12-08 | stand aside (failed validation) | `{"n": 4, "inside": false, "or_min": 30, "trail": "r1"}` | 1.74 | -31.05 |  | n/a |
| 2 | 2018-07-03..2020-06-15 | 2020-12-09..2021-06-04 | stand aside (failed validation) | `{"n": 7, "inside": false, "or_min": 30, "trail": "r1"}` | -0.45 | -3.24 |  | n/a |
| 3 | 2018-12-27..2020-12-08 | 2021-06-07..2021-11-29 | traded | `{"n": 4, "inside": false, "or_min": 5, "trail": "r1"}` | 0.33 | 1.55 | 32 | 21.10 |
| 4 | 2019-06-25..2021-06-04 | 2021-11-30..2022-05-26 | traded | `{"n": 4, "inside": false, "or_min": 5, "trail": "r1"}` | 0.83 | 0.66 | 34 | 517.20 |
| 5 | 2019-12-18..2021-11-29 | 2022-05-27..2022-11-18 | stand aside (failed validation) | `{"n": 4, "inside": false, "or_min": 5, "trail": "none"}` | 0.41 | -16.50 |  | n/a |
| 6 | 2020-06-16..2022-05-26 | 2022-11-21..2023-05-17 | traded | `{"n": 4, "inside": false, "or_min": 5, "trail": "r1"}` | 1.64 | 4.80 | 32 | -486.40 |
| 7 | 2020-12-09..2022-11-18 | 2023-05-18..2023-11-09 | stand aside (failed validation) | `{"n": 4, "inside": false, "or_min": 5, "trail": "r1"}` | 1.19 | -15.20 |  | n/a |
| 8 | 2021-06-07..2023-05-17 | 2023-11-10..2024-05-08 | traded | `{"n": 4, "inside": false, "or_min": 5, "trail": "r1"}` | 0.32 | 2.79 | 27 | 133.35 |
| 9 | 2021-11-30..2023-11-09 | 2024-05-09..2024-10-31 | traded | `{"n": 4, "inside": false, "or_min": 5, "trail": "r1"}` | 0.40 | 4.94 | 31 | -208.45 |
| 10 | 2022-05-27..2024-05-08 | 2024-11-01..2025-04-30 | stand aside (failed validation) | `{"n": 4, "inside": false, "or_min": 15, "trail": "r1"}` | 0.21 | -1.66 |  | n/a |
| 11 | 2022-11-21..2024-10-31 | 2025-05-01..2025-08-28 | stand aside (failed validation) | `{"n": 7, "inside": false, "or_min": 30, "trail": "r1"}` | 0.40 | -11.78 |  | n/a |

# macro_announcement@v1: **FAIL**

_Run 20260928T225417Z_macro_announcement_v1 | code 32939a37b38af0fe | data db95f4d5db35e3eb | research ['2010-06-08', '2025-08-28'] | vault from 2025-09-01_

## Hypothesis
Macro announcement premium (Savor & Wilson 2013; Lucca & Moench 2015). Hypothesis: holding the equity-index future LONG through a Lucid session that contains a scheduled CPI, Employment Situation (jobs report) or FOMC statement earns more than holding it on a random session (day_shuffle null) - investors are paid for bearing the announcement risk. Rules: session is an NYSE trading day and its date is in the chosen event set -> market buy at the 18:00 reopen (the evening before the release). exit = flat: hold to the 16:44 Lucid flat (the announcement-day return, Savor & Wilson) | pre: sell 5 minutes before the first chosen release of the day (08:25 for CPI/jobs; for FOMC 12:25 on the 2011-12 press-conference days, 14:10 on other meetings to 2012, 13:55 from 2013) - the pre-announcement drift (Lucca & Moench). No stop (the Lucid daily loss limit applies in every simulated eval). events = fomc | cpi_nfp | all. Ablation: events = every -> every NYSE session with a calendar-free exit (flat, or 12:25 for pre): no announcement timing, the plain drift. Releases on NYSE holidays (Good Friday jobs reports) are not traded. Refuses to run on sessions after the calendar's covers_through date. [research-period calendar sha256 2e9cabb0c4b26fb1]

## Why it FAILED
- stitched test t-stat 0.42 < 1.0
- null test 'day_shuffle': beats only 56% of random alternatives
- null test 'random_direction': beats only 74% of random alternatives

## Stitched walk-forward TEST (the only evidence that counts)
- trades 270 | win rate 59% | expectancy $5.23 | t 0.42 | PF 1.10
- gross $2,132.50 | costs $721.25 | NET $1,411.25
- cost stress x1.5: $3.89/trade
- folds: 26 total, 20 traded, 65% of traded profitable

## Back-to-back evals at 1 micro (INFORMATION under kill criteria v4 - a breach fails that eval only)
- lucid_pro_50k: BREACHED max loss hit intraday in eval #1 on 2022-02-04 | evals passed 0 of 1 started
- lucid_pro_50k_owner: BREACHED max loss hit intraday in eval #1 on 2022-02-04 | evals passed 0 of 1 started

## Eval readout (INFORMATION ONLY - economics; the verdict uses the hard constraint above)
- lucid_pro_50k: buying one eval after another through the test: 1 passed, 3 failed (median 618 trading days to pass) | starting on every 5th test day: pass 6% (median 552.00 trading days), fail 88%
- lucid_pro_50k_owner: buying one eval after another through the test: 1 passed, 3 failed (median 618 trading days to pass) | starting on every 5th test day: pass 6% (median 552.00 trading days), fail 91%

## Lucid eval gate: evals started every few test days, each must pass within the horizon (verdict under v4, information under v5)
- lucid_pro_50k: best size 25 micros -> pass 28%, fail 52%, median 20 trading days to pass (493 evals)
- lucid_pro_50k_owner: best size 15 micros -> pass 9%, fail 56%, median 44 trading days to pass (493 evals)

## Lucid money gate (v5, the verdict): expected $ per eval bought, bootstrapping the test days
- lucid_pro_50k: best size 5 micros (asap payouts) -> expected $140.18 per eval (fee list), pass 39%
- lucid_pro_50k_owner: best size 5 micros (cap payouts) -> expected $61.44 per eval (fee list), pass 29%

## Null tests (share of random alternatives beaten)
- day_shuffle: 56%
- random_direction: 74%

## Robustness and multiple testing
- one-step parameter perturbations profitable in test: 60%
- deflated Sharpe vs 35 family evaluations ever run: 0.05
- PBO over the full grid (research period): 0.52
- ledger before this run: 4284 trials, 34 family evaluations

## Ablations (component removed -> test expectancy)
- without announcement_timing: $6.24/trade (2459 trades, 20 folds) vs $5.23 with it

## Regimes (stitched test)
| dimension | regime | trades | $/trade | t | PF |
|---|---|---|---|---|---|
| volatility | high | 91 | -38.24 | -1.24 | 0.64 |
| volatility | low | 107 | 23.30 | 1.74 | 1.70 |
| volatility | mid | 72 | 33.29 | 2.40 | 2.58 |
| trend_20d | down | 18 | 69.33 | 0.67 | 1.71 |
| trend_20d | range | 164 | -7.51 | -0.48 | 0.88 |
| trend_20d | up | 88 | 15.85 | 1.19 | 1.50 |
| session | asia | 270 | 5.23 | 0.42 | 1.10 |
| weekday | Monday | 31 | 42.36 | 2.02 | 2.86 |
| weekday | Thursday | 128 | -4.45 | -0.25 | 0.93 |
| weekday | Tuesday | 79 | 13.47 | 0.58 | 1.28 |
| weekday | Wednesday | 32 | -12.40 | -0.27 | 0.83 |
| year | 2012 | 4 | -8.01 | -1.42 | 0.18 |
| year | 2013 | 16 | -0.48 | -0.08 | 0.95 |
| year | 2014 | 27 | -0.08 | -0.02 | 0.99 |
| year | 2015 | 12 | 16.88 | 0.89 | 2.57 |
| year | 2016 | 24 | -0.72 | -0.05 | 0.97 |
| year | 2017 | 24 | 32.61 | 2.85 | 4.08 |
| year | 2018 | 15 | -53.90 | -0.98 | 0.52 |
| year | 2019 | 24 | 89.72 | 2.75 | 5.56 |
| year | 2020 | 6 | -198.95 | -2.10 | 0.00 |
| year | 2021 | 20 | 2.77 | 0.04 | 1.02 |
| year | 2022 | 16 | -84.53 | -1.14 | 0.46 |
| year | 2023 | 31 | 38.59 | 2.07 | 2.96 |
| year | 2024 | 31 | 43.18 | 0.93 | 2.02 |
| year | 2025 | 20 | -45.19 | -0.52 | 0.69 |
| direction | long | 270 | 5.23 | 0.42 | 1.10 |

## Walk-forward folds
| fold | train | test | action | pick | train t | val $/trade | test trades | test net |
|---|---|---|---|---|---|---|---|---|
| 0 | 2010-06-08..2012-05-17 | 2012-11-12..2013-05-14 | traded | `{"events": "all", "exit": "pre"}` | 0.24 | 1.97 | 16 | -24.70 |
| 1 | 2010-12-01..2012-11-09 | 2013-05-15..2013-11-11 | stand aside (failed validation) | `{"events": "all", "exit": "pre"}` | 0.81 | -1.54 |  | n/a |
| 2 | 2011-05-30..2013-05-14 | 2013-11-12..2014-05-14 | traded | `{"events": "all", "exit": "pre"}` | 0.66 | 2.45 | 16 | -31.20 |
| 3 | 2011-11-22..2013-11-11 | 2014-05-15..2014-11-13 | traded | `{"events": "cpi_nfp", "exit": "pre"}` | 1.87 | 6.67 | 12 | 4.60 |
| 4 | 2012-05-18..2014-05-14 | 2014-11-14..2015-05-13 | traded | `{"events": "cpi_nfp", "exit": "pre"}` | 1.46 | 0.38 | 11 | -75.20 |
| 5 | 2012-11-12..2014-11-13 | 2015-05-14..2015-11-05 | stand aside (failed validation) | `{"events": "cpi_nfp", "exit": "pre"}` | 1.01 | -6.84 |  | n/a |
| 6 | 2013-05-15..2015-05-13 | 2015-11-06..2016-05-04 | traded | `{"events": "cpi_nfp", "exit": "flat"}` | 1.01 | 32.03 | 12 | 87.10 |
| 7 | 2013-11-12..2015-11-05 | 2016-05-05..2016-10-27 | traded | `{"events": "cpi_nfp", "exit": "flat"}` | 1.21 | 7.26 | 12 | 109.10 |
| 8 | 2014-05-15..2016-05-04 | 2016-10-28..2017-04-26 | traded | `{"events": "cpi_nfp", "exit": "flat"}` | 1.12 | 9.09 | 11 | 369.80 |
| 9 | 2014-11-14..2016-10-27 | 2017-04-27..2017-10-19 | traded | `{"events": "cpi_nfp", "exit": "flat"}` | 1.08 | 33.62 | 12 | 435.60 |
| 10 | 2015-05-14..2017-04-26 | 2017-10-20..2018-04-18 | traded | `{"events": "all", "exit": "flat"}` | 1.89 | 27.53 | 15 | -298.00 |
| 11 | 2015-11-06..2017-10-19 | 2018-04-19..2018-10-10 | stand aside (failed validation) | `{"events": "cpi_nfp", "exit": "flat"}` | 1.99 | -15.28 |  | n/a |
| 12 | 2016-05-05..2018-04-18 | 2018-10-11..2019-04-08 | traded | `{"events": "cpi_nfp", "exit": "flat"}` | 0.95 | 87.48 | 12 | 157.10 |
| 13 | 2016-10-28..2018-10-10 | 2019-04-09..2019-10-02 | traded | `{"events": "cpi_nfp", "exit": "flat"}` | 1.77 | 13.09 | 11 | 781.80 |
| 14 | 2017-04-27..2019-04-08 | 2019-10-03..2020-03-30 | traded | `{"events": "cpi_nfp", "exit": "flat"}` | 1.19 | 71.07 | 12 | -438.90 |
| 15 | 2017-10-20..2019-10-02 | 2020-03-31..2020-09-23 | stand aside (failed validation) | `{"events": "cpi_nfp", "exit": "flat"}` | 1.36 | -36.57 |  | n/a |
| 16 | 2018-04-19..2020-03-30 | 2020-09-24..2021-03-22 | stand aside (failed validation) | `{"events": "cpi_nfp", "exit": "flat"}` | 1.09 | -13.25 |  | n/a |
| 17 | 2018-10-11..2020-09-23 | 2021-03-23..2021-09-14 | traded | `{"events": "all", "exit": "flat"}` | 0.28 | 7.05 | 14 | 679.20 |
| 18 | 2019-04-09..2021-03-22 | 2021-09-15..2022-03-10 | traded | `{"events": "cpi_nfp", "exit": "flat"}` | 0.31 | 56.75 | 12 | -2,858.90 |
| 19 | 2019-10-03..2021-09-14 | 2022-03-11..2022-09-05 | stand aside (failed validation) | `{"events": "all", "exit": "flat"}` | 0.35 | -70.76 |  | n/a |
| 20 | 2020-03-31..2022-03-10 | 2022-09-06..2023-03-02 | traded | `{"events": "all", "exit": "pre"}` | 0.19 | 108.20 | 15 | 907.00 |
| 21 | 2020-09-24..2022-09-05 | 2023-03-03..2023-08-25 | traded | `{"events": "all", "exit": "pre"}` | 0.61 | 60.47 | 15 | 607.50 |
| 22 | 2021-03-23..2023-03-02 | 2023-08-28..2024-02-21 | traded | `{"events": "all", "exit": "pre"}` | 1.64 | 40.50 | 16 | 359.80 |
| 23 | 2021-09-15..2023-08-25 | 2024-02-22..2024-08-16 | traded | `{"events": "all", "exit": "pre"}` | 1.93 | 22.49 | 15 | 1,004.25 |
| 24 | 2022-03-11..2024-02-21 | 2024-08-19..2025-02-12 | traded | `{"events": "all", "exit": "pre"}` | 2.94 | 66.95 | 16 | 455.30 |
| 25 | 2022-09-06..2024-08-16 | 2025-02-13..2025-08-08 | traded | `{"events": "all", "exit": "pre"}` | 2.00 | 28.46 | 15 | -820.00 |

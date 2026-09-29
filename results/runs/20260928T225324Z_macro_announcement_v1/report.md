# macro_announcement@v1: **FAIL**

_Run 20260928T225324Z_macro_announcement_v1 | code 32939a37b38af0fe | data 6e1877dd850847a9 | research ['2010-06-08', '2025-08-28'] | vault from 2025-09-01_

## Hypothesis
Macro announcement premium (Savor & Wilson 2013; Lucca & Moench 2015). Hypothesis: holding the equity-index future LONG through a Lucid session that contains a scheduled CPI, Employment Situation (jobs report) or FOMC statement earns more than holding it on a random session (day_shuffle null) - investors are paid for bearing the announcement risk. Rules: session is an NYSE trading day and its date is in the chosen event set -> market buy at the 18:00 reopen (the evening before the release). exit = flat: hold to the 16:44 Lucid flat (the announcement-day return, Savor & Wilson) | pre: sell 5 minutes before the first chosen release of the day (08:25 for CPI/jobs; for FOMC 12:25 on the 2011-12 press-conference days, 14:10 on other meetings to 2012, 13:55 from 2013) - the pre-announcement drift (Lucca & Moench). No stop (the Lucid daily loss limit applies in every simulated eval). events = fomc | cpi_nfp | all. Ablation: events = every -> every NYSE session with a calendar-free exit (flat, or 12:25 for pre): no announcement timing, the plain drift. Releases on NYSE holidays (Good Friday jobs reports) are not traded. Refuses to run on sessions after the calendar's covers_through date. [research-period calendar sha256 2e9cabb0c4b26fb1]

## Why it FAILED
- stitched test t-stat 0.53 < 1.0
- null test 'day_shuffle': beats only 64% of random alternatives
- null test 'random_direction': beats only 86% of random alternatives

## Stitched walk-forward TEST (the only evidence that counts)
- trades 256 | win rate 55% | expectancy $4.20 | t 0.53 | PF 1.12
- gross $2,135.00 | costs $1,060.83 | NET $1,074.17
- cost stress x1.5: $2.12/trade
- folds: 26 total, 19 traded, 63% of traded profitable

## Back-to-back evals at 1 micro (INFORMATION under kill criteria v4 - a breach fails that eval only)
- lucid_pro_50k: no breach | evals passed 0 of 1 started
- lucid_pro_50k_owner: no breach | evals passed 0 of 1 started

## Eval readout (INFORMATION ONLY - economics; the verdict uses the hard constraint above)
- lucid_pro_50k: buying one eval after another through the test: 0 passed, 0 failed | starting on every 5th test day: pass 0% (median n/a trading days), fail 0%
- lucid_pro_50k_owner: buying one eval after another through the test: 0 passed, 0 failed | starting on every 5th test day: pass 0% (median n/a trading days), fail 0%

## Lucid eval gate: evals started every few test days, each must pass within the horizon (verdict under v4, information under v5)
- lucid_pro_50k: best size 30 micros -> pass 30%, fail 62%, median 20 trading days to pass (467 evals)
- lucid_pro_50k_owner: best size 15 micros -> pass 10%, fail 50%, median 43 trading days to pass (467 evals)

## Lucid money gate (v5, the verdict): expected $ per eval bought, bootstrapping the test days
- lucid_pro_50k: best size 6 micros (asap payouts) -> expected $72.36 per eval (fee list), pass 35%
- lucid_pro_50k_owner: best size 6 micros (cap payouts) -> expected $17.34 per eval (fee list), pass 28%

## Null tests (share of random alternatives beaten)
- day_shuffle: 64%
- random_direction: 86%

## Robustness and multiple testing
- one-step parameter perturbations profitable in test: 51%
- deflated Sharpe vs 34 family evaluations ever run: 0.06
- PBO over the full grid (research period): 0.47
- ledger before this run: 4276 trials, 33 family evaluations

## Ablations (component removed -> test expectancy)
- without announcement_timing: $4.02/trade (2333 trades, 19 folds) vs $4.20 with it

## Regimes (stitched test)
| dimension | regime | trades | $/trade | t | PF |
|---|---|---|---|---|---|
| volatility | high | 74 | -23.19 | -1.04 | 0.67 |
| volatility | low | 107 | 7.08 | 0.92 | 1.30 |
| volatility | mid | 75 | 27.10 | 2.61 | 2.34 |
| trend_20d | down | 16 | -53.89 | -0.74 | 0.57 |
| trend_20d | range | 159 | 9.12 | 0.96 | 1.26 |
| trend_20d | up | 81 | 6.01 | 0.74 | 1.30 |
| session | asia | 256 | 4.20 | 0.53 | 1.12 |
| weekday | Monday | 28 | 7.41 | 0.50 | 1.27 |
| weekday | Thursday | 121 | 5.88 | 0.49 | 1.15 |
| weekday | Tuesday | 76 | 0.26 | 0.02 | 1.01 |
| weekday | Wednesday | 31 | 4.37 | 0.17 | 1.12 |
| year | 2012 | 4 | -1.86 | -0.29 | 0.69 |
| year | 2013 | 12 | -1.86 | -0.17 | 0.88 |
| year | 2014 | 15 | 11.72 | 0.77 | 2.09 |
| year | 2015 | 23 | 10.96 | 0.52 | 1.31 |
| year | 2016 | 26 | -9.58 | -0.71 | 0.71 |
| year | 2017 | 28 | 15.93 | 2.39 | 3.35 |
| year | 2018 | 15 | -53.87 | -1.20 | 0.45 |
| year | 2019 | 13 | 89.84 | 2.90 | 48.38 |
| year | 2020 | 12 | -121.28 | -2.39 | 0.07 |
| year | 2021 | 20 | 32.61 | 0.90 | 1.73 |
| year | 2022 | 10 | 84.36 | 4.08 | 18.66 |
| year | 2023 | 31 | 21.93 | 2.12 | 2.66 |
| year | 2024 | 31 | 15.01 | 0.72 | 1.66 |
| year | 2025 | 16 | -66.66 | -0.98 | 0.43 |
| direction | long | 256 | 4.20 | 0.53 | 1.12 |

## Walk-forward folds
| fold | train | test | action | pick | train t | val $/trade | test trades | test net |
|---|---|---|---|---|---|---|---|---|
| 0 | 2010-06-08..2012-05-17 | 2012-11-12..2013-05-14 | traded | `{"events": "all", "exit": "pre"}` | -0.21 | 2.55 | 16 | -29.70 |
| 1 | 2010-12-01..2012-11-09 | 2013-05-15..2013-11-11 | stand aside (failed validation) | `{"events": "all", "exit": "pre"}` | 0.44 | -1.86 |  | n/a |
| 2 | 2011-05-30..2013-05-14 | 2013-11-12..2014-05-14 | stand aside (failed validation) | `{"events": "all", "exit": "pre"}` | 0.30 | -0.49 |  | n/a |
| 3 | 2011-11-22..2013-11-11 | 2014-05-15..2014-11-13 | traded | `{"events": "cpi_nfp", "exit": "pre"}` | 1.32 | 6.01 | 12 | -62.90 |
| 4 | 2012-05-18..2014-05-14 | 2014-11-14..2015-05-13 | traded | `{"events": "cpi_nfp", "exit": "flat"}` | 1.46 | 9.91 | 11 | 68.80 |
| 5 | 2012-11-12..2014-11-13 | 2015-05-14..2015-11-05 | traded | `{"events": "cpi_nfp", "exit": "flat"}` | 1.68 | 6.25 | 11 | 130.05 |
| 6 | 2013-05-15..2015-05-13 | 2015-11-06..2016-05-04 | traded | `{"events": "cpi_nfp", "exit": "flat"}` | 1.02 | 11.82 | 12 | 13.35 |
| 7 | 2013-11-12..2015-11-05 | 2016-05-05..2016-10-27 | traded | `{"events": "cpi_nfp", "exit": "flat"}` | 0.92 | 1.11 | 12 | 103.35 |
| 8 | 2014-05-15..2016-05-04 | 2016-10-28..2017-04-26 | traded | `{"events": "all", "exit": "flat"}` | 0.64 | 12.22 | 14 | 184.95 |
| 9 | 2014-11-14..2016-10-27 | 2017-04-27..2017-10-19 | traded | `{"events": "all", "exit": "flat"}` | 0.65 | 13.21 | 15 | 170.75 |
| 10 | 2015-05-14..2017-04-26 | 2017-10-20..2018-04-18 | traded | `{"events": "all", "exit": "flat"}` | 1.29 | 11.38 | 15 | -234.25 |
| 11 | 2015-11-06..2017-10-19 | 2018-04-19..2018-10-10 | stand aside (failed validation) | `{"events": "cpi_nfp", "exit": "flat"}` | 1.51 | -18.05 |  | n/a |
| 12 | 2016-05-05..2018-04-18 | 2018-10-11..2019-04-08 | traded | `{"events": "cpi_nfp", "exit": "flat"}` | 0.64 | 52.28 | 12 | -46.65 |
| 13 | 2016-10-28..2018-10-10 | 2019-04-09..2019-10-02 | stand aside (failed validation) | `{"events": "cpi_nfp", "exit": "flat"}` | 1.30 | -3.89 |  | n/a |
| 14 | 2017-04-27..2019-04-08 | 2019-10-03..2020-03-30 | traded | `{"events": "cpi_nfp", "exit": "flat"}` | 0.57 | 61.14 | 12 | -435.40 |
| 15 | 2017-10-20..2019-10-02 | 2020-03-31..2020-09-23 | stand aside (failed validation) | `{"events": "cpi_nfp", "exit": "flat"}` | 1.05 | -36.28 |  | n/a |
| 16 | 2018-04-19..2020-03-30 | 2020-09-24..2021-03-22 | traded | `{"events": "cpi_nfp", "exit": "flat"}` | 0.74 | 11.60 | 12 | 382.10 |
| 17 | 2018-10-11..2020-09-23 | 2021-03-23..2021-09-14 | traded | `{"events": "all", "exit": "flat"}` | 0.28 | 12.83 | 14 | -92.55 |
| 18 | 2019-04-09..2021-03-22 | 2021-09-15..2022-03-10 | stand aside (failed validation) | `{"events": "cpi_nfp", "exit": "flat"}` | 0.62 | -1.25 |  | n/a |
| 19 | 2019-10-03..2021-09-14 | 2022-03-11..2022-09-05 | stand aside (failed validation) | `{"events": "all", "exit": "flat"}` | 0.22 | -15.37 |  | n/a |
| 20 | 2020-03-31..2022-03-10 | 2022-09-06..2023-03-02 | traded | `{"events": "all", "exit": "pre"}` | 0.41 | 61.22 | 15 | 793.25 |
| 21 | 2020-09-24..2022-09-05 | 2023-03-03..2023-08-25 | traded | `{"events": "all", "exit": "pre"}` | 0.37 | 52.88 | 15 | 384.50 |
| 22 | 2021-03-23..2023-03-02 | 2023-08-28..2024-02-21 | traded | `{"events": "all", "exit": "pre"}` | 1.80 | 25.63 | 16 | 196.55 |
| 23 | 2021-09-15..2023-08-25 | 2024-02-22..2024-08-16 | traded | `{"events": "all", "exit": "pre"}` | 2.34 | 12.28 | 15 | 446.38 |
| 24 | 2022-03-11..2024-02-21 | 2024-08-19..2025-02-12 | traded | `{"events": "all", "exit": "pre"}` | 3.55 | 29.76 | 16 | 167.80 |
| 25 | 2022-09-06..2024-08-16 | 2025-02-13..2025-08-08 | traded | `{"events": "cpi_nfp", "exit": "pre"}` | 2.64 | 6.84 | 11 | -1,066.20 |

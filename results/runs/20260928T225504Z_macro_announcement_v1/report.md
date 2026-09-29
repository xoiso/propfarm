# macro_announcement@v1: **FAIL**

_Run 20260928T225504Z_macro_announcement_v1 | code 32939a37b38af0fe | data 90aa78d913f0a729 | research ['2017-07-11', '2025-08-28'] | vault from 2025-09-01_

## Hypothesis
Macro announcement premium (Savor & Wilson 2013; Lucca & Moench 2015). Hypothesis: holding the equity-index future LONG through a Lucid session that contains a scheduled CPI, Employment Situation (jobs report) or FOMC statement earns more than holding it on a random session (day_shuffle null) - investors are paid for bearing the announcement risk. Rules: session is an NYSE trading day and its date is in the chosen event set -> market buy at the 18:00 reopen (the evening before the release). exit = flat: hold to the 16:44 Lucid flat (the announcement-day return, Savor & Wilson) | pre: sell 5 minutes before the first chosen release of the day (08:25 for CPI/jobs; for FOMC 12:25 on the 2011-12 press-conference days, 14:10 on other meetings to 2012, 13:55 from 2013) - the pre-announcement drift (Lucca & Moench). No stop (the Lucid daily loss limit applies in every simulated eval). events = fomc | cpi_nfp | all. Ablation: events = every -> every NYSE session with a calendar-free exit (flat, or 12:25 for pre): no announcement timing, the plain drift. Releases on NYSE holidays (Good Friday jobs reports) are not traded. Refuses to run on sessions after the calendar's covers_through date. [research-period calendar sha256 2e9cabb0c4b26fb1]

## Why it FAILED
- stitched test expectancy $-0.54/trade is not positive after costs
- stitched test t-stat -0.05 < 1.0
- loses money at 1.5x costs ($-2.12/trade)
- null test 'day_shuffle': beats only 60% of random alternatives
- null test 'random_direction': beats only 60% of random alternatives

## Stitched walk-forward TEST (the only evidence that counts)
- trades 88 | win rate 58% | expectancy $-0.54 | t -0.05 | PF 0.98
- gross $230.00 | costs $277.60 | NET $-47.60
- cost stress x1.5: $-2.12/trade
- folds: 12 total, 6 traded, 50% of traded profitable

## Back-to-back evals at 1 micro (INFORMATION under kill criteria v4 - a breach fails that eval only)
- lucid_pro_50k: no breach | evals passed 0 of 1 started
- lucid_pro_50k_owner: no breach | evals passed 0 of 1 started

## Eval readout (INFORMATION ONLY - economics; the verdict uses the hard constraint above)
- lucid_pro_50k: buying one eval after another through the test: 0 passed, 0 failed | starting on every 5th test day: pass 0% (median n/a trading days), fail 0%
- lucid_pro_50k_owner: buying one eval after another through the test: 0 passed, 0 failed | starting on every 5th test day: pass 0% (median n/a trading days), fail 0%

## Lucid eval gate: evals started every few test days, each must pass within the horizon (verdict under v4, information under v5)
- lucid_pro_50k: best size 30 micros -> pass 44%, fail 54%, median 24 trading days to pass (140 evals)
- lucid_pro_50k_owner: best size 25 micros -> pass 19%, fail 59%, median 40 trading days to pass (140 evals)

## Lucid money gate (v5, the verdict): expected $ per eval bought, bootstrapping the test days
- lucid_pro_50k: best size 20 micros (asap payouts) -> expected $237.66 per eval (fee list), pass 43%
- lucid_pro_50k_owner: best size 15 micros (asap payouts) -> expected $67.37 per eval (fee list), pass 27%

## Null tests (share of random alternatives beaten)
- day_shuffle: 60%
- random_direction: 60%

## Robustness and multiple testing
- one-step parameter perturbations profitable in test: 69%
- deflated Sharpe vs 36 family evaluations ever run: 0.01
- PBO over the full grid (research period): 0.22
- ledger before this run: 4292 trials, 35 family evaluations

## Ablations (component removed -> test expectancy)
- without announcement_timing: $-5.50/trade (735 trades, 6 folds) vs $-0.54 with it

## Regimes (stitched test)
| dimension | regime | trades | $/trade | t | PF |
|---|---|---|---|---|---|
| volatility | high | 22 | -19.87 | -0.64 | 0.67 |
| volatility | low | 40 | 7.26 | 0.52 | 1.26 |
| volatility | mid | 26 | 3.82 | 0.28 | 1.16 |
| trend_20d | down | 6 | -78.45 | -1.06 | 0.31 |
| trend_20d | range | 66 | 5.89 | 0.58 | 1.23 |
| trend_20d | up | 16 | 2.13 | 0.07 | 1.05 |
| session | asia | 88 | -0.54 | -0.05 | 0.98 |
| weekday | Monday | 13 | -26.78 | -0.82 | 0.49 |
| weekday | Thursday | 35 | 3.13 | 0.21 | 1.11 |
| weekday | Tuesday | 32 | 0.69 | 0.03 | 1.02 |
| weekday | Wednesday | 8 | 21.11 | 1.21 | 2.83 |
| year | 2020 | 11 | -74.84 | -1.28 | 0.39 |
| year | 2021 | 15 | -3.40 | -0.09 | 0.95 |
| year | 2022 | 19 | 27.92 | 2.61 | 4.26 |
| year | 2023 | 31 | 11.14 | 1.26 | 1.88 |
| year | 2024 | 12 | -4.10 | -0.41 | 0.71 |
| direction | long | 88 | -0.54 | -0.05 | 0.98 |

## Walk-forward folds
| fold | train | test | action | pick | train t | val $/trade | test trades | test net |
|---|---|---|---|---|---|---|---|---|
| 0 | 2017-07-11..2019-06-24 | 2019-12-18..2020-06-15 | traded | `{"events": "cpi_nfp", "exit": "flat"}` | 1.27 | 24.59 | 11 | -823.20 |
| 1 | 2018-01-05..2019-12-17 | 2020-06-16..2020-12-08 | stand aside (failed validation) | `{"events": "cpi_nfp", "exit": "flat"}` | 1.65 | -74.84 |  | n/a |
| 2 | 2018-07-03..2020-06-15 | 2020-12-09..2021-06-04 | stand aside (failed validation) | `{"events": "cpi_nfp", "exit": "flat"}` | -0.06 | -0.43 |  | n/a |
| 3 | 2018-12-27..2020-12-08 | 2021-06-07..2021-11-29 | traded | `{"events": "all", "exit": "flat"}` | 0.65 | 5.27 | 15 | -51.00 |
| 4 | 2019-06-25..2021-06-04 | 2021-11-30..2022-05-26 | stand aside (failed validation) | `{"events": "all", "exit": "flat"}` | 0.08 | -3.40 |  | n/a |
| 5 | 2019-12-18..2021-11-29 | 2022-05-27..2022-11-18 | traded | `{"events": "all", "exit": "pre"}` | 0.84 | 4.27 | 16 | 421.30 |
| 6 | 2020-06-16..2022-05-26 | 2022-11-21..2023-05-17 | traded | `{"events": "all", "exit": "pre"}` | 1.10 | 26.33 | 15 | 277.00 |
| 7 | 2020-12-09..2022-11-18 | 2023-05-18..2023-11-09 | traded | `{"events": "all", "exit": "pre"}` | 1.43 | 18.47 | 15 | 169.00 |
| 8 | 2021-06-07..2023-05-17 | 2023-11-10..2024-05-08 | traded | `{"events": "all", "exit": "pre"}` | 2.11 | 11.27 | 16 | -40.70 |
| 9 | 2021-11-30..2023-11-09 | 2024-05-09..2024-10-31 | stand aside (failed validation) | `{"events": "all", "exit": "pre"}` | 1.73 | -2.54 |  | n/a |
| 10 | 2022-05-27..2024-05-08 | 2024-11-01..2025-04-30 | stand aside (failed validation) | `{"events": "cpi_nfp", "exit": "pre"}` | 3.54 | -11.70 |  | n/a |
| 11 | 2022-11-21..2024-10-31 | 2025-05-01..2025-08-28 | stand aside (failed validation) | `{"events": "cpi_nfp", "exit": "pre"}` | 1.30 | -47.95 |  | n/a |

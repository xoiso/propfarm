# gamma_momentum@v1: **FAIL**

_Run 20260929T034833Z_gamma_momentum_v1 | code e45aec806a24601b | data 6e1877dd850847a9 | research ['2010-06-08', '2025-08-28'] | vault from 2025-09-01_

## Hypothesis
Negative-gamma intraday momentum (Baltussen, Da, Lammers & Martens 2021). Hypothesis: on sessions that follow a day when S&P option dealers were short gamma, the move from the previous 16:00 cash close to `entry` continues into the 16:00 close, because dealers' hedging trades in the same direction. Rules (NYSE sessions only): gamma = neg -> the latest published GEX (dated before the session) is below 0 | low20 -> it is in the lowest 20% of its previous year (no trade if the latest GEX is > 7 days old). r = last price before `entry` / previous NYSE session's cash close (16:00, or its last bar on an early-close day) - 1; |r| >= thr x sigma (thr 0 = any move). Trade sign(r) with a market order at `entry` (15:30 = the paper's last half hour | 15:45), exit at 16:00. No stop (the Lucid daily loss limit applies in every simulated eval). Skipped: early-close days (no bar at `entry`). Ablation: gamma = any -> the same rule on every session with GEX available (the unconditional momentum that failed before; the filter must beat it).

## Why it FAILED
- stitched test t-stat 0.89 < 1.0
- parameter spike: only 43% of one-step perturbations profitable in test
- only 30% of traded walk-forward folds profitable

## Stitched walk-forward TEST (the only evidence that counts)
- trades 258 | win rate 51% | expectancy $5.03 | t 0.89 | PF 1.22
- gross $2,220.00 | costs $922.35 | NET $1,297.65
- cost stress x1.5: $3.24/trade
- folds: 26 total, 10 traded, 30% of traded profitable

## Back-to-back evals at 1 micro (INFORMATION under kill criteria v4 - a breach fails that eval only)
- lucid_pro_50k: no breach | evals passed 0 of 1 started
- lucid_pro_50k_owner: no breach | evals passed 0 of 1 started

## Eval readout (INFORMATION ONLY - economics; the verdict uses the hard constraint above)
- lucid_pro_50k: buying one eval after another through the test: 0 passed, 0 failed | starting on every 5th test day: pass 0% (median n/a trading days), fail 0%
- lucid_pro_50k_owner: buying one eval after another through the test: 0 passed, 0 failed | starting on every 5th test day: pass 0% (median n/a trading days), fail 0%

## Lucid eval gate: evals started every few test days, each must pass within the horizon (verdict under v4, information under v5)
- lucid_pro_50k: best size 40 micros -> pass 26%, fail 46%, median 17 trading days to pass (241 evals)
- lucid_pro_50k_owner: best size 20 micros -> pass 18%, fail 39%, median 25 trading days to pass (241 evals)

## Lucid money gate (v5, the verdict): expected $ per eval bought, bootstrapping the test days
- lucid_pro_50k: best size 10 micros (asap payouts) -> expected $73.75 per eval (fee list), pass 35%
- lucid_pro_50k_owner: best size 6 micros (asap payouts) -> expected $-6.92 per eval (fee list), pass 26%

## Null tests (share of random alternatives beaten)
- day_shuffle: 99%
- random_direction: 96%

## Robustness and multiple testing
- one-step parameter perturbations profitable in test: 43%
- deflated Sharpe vs 39 family evaluations ever run: 0.09
- PBO over the full grid (research period): 0.11
- ledger before this run: 5806 trials, 38 family evaluations

## Ablations (component removed -> test expectancy)
- without gamma_filter: $-0.47/trade (1092 trades, 10 folds) vs $5.03 with it

## Regimes (stitched test)
| dimension | regime | trades | $/trade | t | PF |
|---|---|---|---|---|---|
| volatility | high | 182 | 9.02 | 1.16 | 1.34 |
| volatility | low | 18 | -0.24 | -0.02 | 0.99 |
| volatility | mid | 58 | -5.86 | -1.19 | 0.61 |
| trend_20d | down | 66 | 13.30 | 0.68 | 1.29 |
| trend_20d | range | 191 | 2.52 | 0.68 | 1.17 |
| trend_20d | up | 1 | -62.33 | n/a | 0.00 |
| session | ny | 258 | 5.03 | 0.89 | 1.22 |
| weekday | Friday | 52 | 2.51 | 0.14 | 1.08 |
| weekday | Monday | 50 | 14.52 | 1.32 | 1.99 |
| weekday | Thursday | 56 | 1.80 | 0.18 | 1.08 |
| weekday | Tuesday | 49 | 11.04 | 0.98 | 1.61 |
| weekday | Wednesday | 51 | -3.94 | -0.30 | 0.87 |
| year | 2014 | 26 | 7.92 | 1.34 | 2.18 |
| year | 2015 | 92 | -0.26 | -0.08 | 0.98 |
| year | 2016 | 6 | -4.41 | -0.82 | 0.42 |
| year | 2018 | 51 | -1.66 | -0.20 | 0.92 |
| year | 2019 | 4 | 12.36 | 0.71 | 2.28 |
| year | 2020 | 32 | 50.60 | 1.34 | 1.88 |
| year | 2022 | 41 | -7.75 | -0.56 | 0.79 |
| year | 2023 | 6 | -20.66 | -0.67 | 0.51 |
| direction | long | 134 | 11.26 | 1.56 | 1.70 |
| direction | short | 124 | -1.70 | -0.19 | 0.94 |

## Walk-forward folds
| fold | train | test | action | pick | train t | val $/trade | test trades | test net |
|---|---|---|---|---|---|---|---|---|
| 0 | 2010-06-08..2012-05-17 | 2012-11-12..2013-05-14 | stand aside (no variant with enough train trades) | `""` | n/a | n/a |  | n/a |
| 1 | 2010-12-01..2012-11-09 | 2013-05-15..2013-11-11 | stand aside (no variant with enough train trades) | `""` | n/a | n/a |  | n/a |
| 2 | 2011-05-30..2013-05-14 | 2013-11-12..2014-05-14 | stand aside (failed validation) | `{"gamma": "neg", "thr": 0.0, "entry": "15:45"}` | 0.08 | 15.18 |  | n/a |
| 3 | 2011-11-22..2013-11-11 | 2014-05-15..2014-11-13 | traded | `{"gamma": "low20", "thr": 0.0, "entry": "15:30"}` | -0.03 | 6.51 | 20 | 66.00 |
| 4 | 2012-05-18..2014-05-14 | 2014-11-14..2015-05-13 | traded | `{"gamma": "low20", "thr": 0.0, "entry": "15:30"}` | 0.32 | 3.30 | 41 | 309.68 |
| 5 | 2012-11-12..2014-11-13 | 2015-05-14..2015-11-05 | traded | `{"gamma": "low20", "thr": 0.0, "entry": "15:30"}` | 1.14 | 7.55 | 57 | -193.78 |
| 6 | 2013-05-15..2015-05-13 | 2015-11-06..2016-05-04 | stand aside (failed validation) | `{"gamma": "low20", "thr": 0.0, "entry": "15:30"}` | 1.73 | -3.40 |  | n/a |
| 7 | 2013-11-12..2015-11-05 | 2016-05-05..2016-10-27 | traded | `{"gamma": "low20", "thr": 0.0, "entry": "15:45"}` | 1.24 | 0.63 | 6 | -26.45 |
| 8 | 2014-05-15..2016-05-04 | 2016-10-28..2017-04-26 | stand aside (failed validation) | `{"gamma": "low20", "thr": 0.0, "entry": "15:45"}` | 0.98 | -4.41 |  | n/a |
| 9 | 2014-11-14..2016-10-27 | 2017-04-27..2017-10-19 | stand aside (failed validation) | `{"gamma": "neg", "thr": 0.0, "entry": "15:45"}` | 1.15 | 15.18 |  | n/a |
| 10 | 2015-05-14..2017-04-26 | 2017-10-20..2018-04-18 | stand aside (failed validation) | `{"gamma": "neg", "thr": 0.0, "entry": "15:45"}` | 1.29 | 7.68 |  | n/a |
| 11 | 2015-11-06..2017-10-19 | 2018-04-19..2018-10-10 | traded | `{"gamma": "low20", "thr": 0.0, "entry": "15:30"}` | -0.44 | 6.74 | 17 | -23.28 |
| 12 | 2016-05-05..2018-04-18 | 2018-10-11..2019-04-08 | traded | `{"gamma": "low20", "thr": 0.25, "entry": "15:30"}` | 0.42 | 4.76 | 37 | -49.78 |
| 13 | 2016-10-28..2018-10-10 | 2019-04-09..2019-10-02 | stand aside (failed validation) | `{"gamma": "low20", "thr": 0.25, "entry": "15:30"}` | 0.60 | -1.35 |  | n/a |
| 14 | 2017-04-27..2019-04-08 | 2019-10-03..2020-03-30 | traded | `{"gamma": "neg", "thr": 0.0, "entry": "15:30"}` | 0.42 | 2.92 | 23 | 1,744.02 |
| 15 | 2017-10-20..2019-10-02 | 2020-03-31..2020-09-23 | traded | `{"gamma": "low20", "thr": 0.25, "entry": "15:30"}` | 0.67 | 52.02 | 10 | -87.00 |
| 16 | 2018-04-19..2020-03-30 | 2020-09-24..2021-03-22 | stand aside (failed validation) | `{"gamma": "neg", "thr": 0.0, "entry": "15:30"}` | 1.39 | 19.76 |  | n/a |
| 17 | 2018-10-11..2020-09-23 | 2021-03-23..2021-09-14 | stand aside (failed validation) | `{"gamma": "neg", "thr": 0.0, "entry": "15:30"}` | 1.48 | -45.87 |  | n/a |
| 18 | 2019-04-09..2021-03-22 | 2021-09-15..2022-03-10 | stand aside (failed validation) | `{"gamma": "neg", "thr": 0.25, "entry": "15:30"}` | 1.42 | 14.86 |  | n/a |
| 19 | 2019-10-03..2021-09-14 | 2022-03-11..2022-09-05 | traded | `{"gamma": "low20", "thr": 0.25, "entry": "15:30"}` | 0.49 | 5.55 | 41 | -317.82 |
| 20 | 2020-03-31..2022-03-10 | 2022-09-06..2023-03-02 | stand aside (failed validation) | `{"gamma": "neg", "thr": 0.0, "entry": "15:30"}` | 0.47 | -9.34 |  | n/a |
| 21 | 2020-09-24..2022-09-05 | 2023-03-03..2023-08-25 | traded | `{"gamma": "neg", "thr": 0.25, "entry": "15:45"}` | 0.00 | 5.80 | 6 | -123.95 |
| 22 | 2021-03-23..2023-03-02 | 2023-08-28..2024-02-21 | stand aside (failed validation) | `{"gamma": "neg", "thr": 0.25, "entry": "15:45"}` | 0.50 | -20.66 |  | n/a |
| 23 | 2021-09-15..2023-08-25 | 2024-02-22..2024-08-16 | stand aside (failed validation) | `{"gamma": "neg", "thr": 0.25, "entry": "15:30"}` | 0.38 | -13.99 |  | n/a |
| 24 | 2022-03-11..2024-02-21 | 2024-08-19..2025-02-12 | stand aside (failed validation) | `{"gamma": "neg", "thr": 0.25, "entry": "15:30"}` | -0.11 | -2.33 |  | n/a |
| 25 | 2022-09-06..2024-08-16 | 2025-02-13..2025-08-08 | stand aside (failed validation) | `{"gamma": "neg", "thr": 0.25, "entry": "15:30"}` | 0.51 | n/a |  | n/a |

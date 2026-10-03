# gamma_momentum@v1: **INCONCLUSIVE**

_Run 20260929T034919Z_gamma_momentum_v1 | code e45aec806a24601b | data db95f4d5db35e3eb | research ['2010-06-08', '2025-08-28'] | vault from 2025-09-01_

## Hypothesis
Negative-gamma intraday momentum (Baltussen, Da, Lammers & Martens 2021). Hypothesis: on sessions that follow a day when S&P option dealers were short gamma, the move from the previous 16:00 cash close to `entry` continues into the 16:00 close, because dealers' hedging trades in the same direction. Rules (NYSE sessions only): gamma = neg -> the latest published GEX (dated before the session) is below 0 | low20 -> it is in the lowest 20% of its previous year (no trade if the latest GEX is > 7 days old). r = last price before `entry` / previous NYSE session's cash close (16:00, or its last bar on an early-close day) - 1; |r| >= thr x sigma (thr 0 = any move). Trade sign(r) with a market order at `entry` (15:30 = the paper's last half hour | 15:45), exit at 16:00. No stop (the Lucid daily loss limit applies in every simulated eval). Skipped: early-close days (no bar at `entry`). Ablation: gamma = any -> the same rule on every session with GEX available (the unconditional momentum that failed before; the filter must beat it).

## Why it did not PASS
- oos t-stat 1.16 below PASS bar 2.0
- deflated Sharpe 0.15 below PASS bar 0.95
- min null percentile 0.94 below PASS bar 0.95
- folds positive 0.56 below PASS bar 0.6
- lucid_pro_50k_owner: expected $149 per eval (fee: list) at its best size (8 micros) - below the $150 bar

## Stitched walk-forward TEST (the only evidence that counts)
- trades 246 | win rate 50% | expectancy $8.74 | t 1.16 | PF 1.31
- gross $2,753.00 | costs $602.70 | NET $2,150.30
- cost stress x1.5: $7.52/trade
- folds: 26 total, 9 traded, 56% of traded profitable

## Back-to-back evals at 1 micro (INFORMATION under kill criteria v4 - a breach fails that eval only)
- lucid_pro_50k: no breach | evals passed 0 of 1 started
- lucid_pro_50k_owner: no breach | evals passed 0 of 1 started

## Eval readout (INFORMATION ONLY - economics; the verdict uses the hard constraint above)
- lucid_pro_50k: buying one eval after another through the test: 0 passed, 0 failed | starting on every 5th test day: pass 0% (median 1,456.50 trading days), fail 0%
- lucid_pro_50k_owner: buying one eval after another through the test: 0 passed, 0 failed | starting on every 5th test day: pass 0% (median 1,456.50 trading days), fail 0%

## Lucid eval gate: evals started every few test days, each must pass within the horizon (verdict under v4, information under v5)
- lucid_pro_50k: best size 30 micros -> pass 25%, fail 48%, median 14 trading days to pass (215 evals)
- lucid_pro_50k_owner: best size 12 micros -> pass 16%, fail 29%, median 26 trading days to pass (215 evals)

## Lucid money gate (v5, the verdict): expected $ per eval bought, bootstrapping the test days
- lucid_pro_50k: best size 8 micros (asap payouts) -> expected $279.71 per eval (fee list), pass 42%
- lucid_pro_50k_owner: best size 8 micros (asap payouts) -> expected $148.58 per eval (fee list), pass 31%

## Null tests (share of random alternatives beaten)
- day_shuffle: 100%
- random_direction: 94%

## Robustness and multiple testing
- one-step parameter perturbations profitable in test: 73%
- deflated Sharpe vs 40 family evaluations ever run: 0.15
- PBO over the full grid (research period): 0.49
- ledger before this run: 5818 trials, 39 family evaluations

## Ablations (component removed -> test expectancy)
- without gamma_filter: $1.03/trade (1047 trades, 9 folds) vs $8.74 with it

## Regimes (stitched test)
| dimension | regime | trades | $/trade | t | PF |
|---|---|---|---|---|---|
| volatility | high | 191 | 12.26 | 1.30 | 1.40 |
| volatility | low | 6 | -16.95 | -0.43 | 0.59 |
| volatility | mid | 49 | -1.85 | -0.25 | 0.89 |
| trend_20d | down | 58 | 16.52 | 0.64 | 1.32 |
| trend_20d | range | 187 | 6.45 | 1.10 | 1.31 |
| trend_20d | up | 1 | -12.95 | n/a | 0.00 |
| session | ny | 246 | 8.74 | 1.16 | 1.31 |
| weekday | Friday | 52 | 7.55 | 0.37 | 1.24 |
| weekday | Monday | 51 | 26.29 | 1.50 | 2.14 |
| weekday | Thursday | 47 | -1.81 | -0.13 | 0.94 |
| weekday | Tuesday | 50 | 19.57 | 1.90 | 2.46 |
| weekday | Wednesday | 46 | -10.35 | -0.53 | 0.75 |
| year | 2014 | 20 | -0.57 | -0.12 | 0.92 |
| year | 2015 | 57 | -2.56 | -0.55 | 0.79 |
| year | 2018 | 64 | 8.89 | 1.12 | 1.46 |
| year | 2019 | 24 | 4.05 | 0.59 | 1.33 |
| year | 2020 | 35 | 36.19 | 0.78 | 1.42 |
| year | 2022 | 43 | 10.32 | 0.72 | 1.35 |
| year | 2023 | 3 | -22.95 | -0.26 | 0.68 |
| direction | long | 135 | 14.26 | 1.55 | 1.66 |
| direction | short | 111 | 2.02 | 0.16 | 1.06 |

## Walk-forward folds
| fold | train | test | action | pick | train t | val $/trade | test trades | test net |
|---|---|---|---|---|---|---|---|---|
| 0 | 2010-06-08..2012-05-17 | 2012-11-12..2013-05-14 | stand aside (no variant with enough train trades) | `""` | n/a | n/a |  | n/a |
| 1 | 2010-12-01..2012-11-09 | 2013-05-15..2013-11-11 | stand aside (no variant with enough train trades) | `""` | n/a | n/a |  | n/a |
| 2 | 2011-05-30..2013-05-14 | 2013-11-12..2014-05-14 | stand aside (failed validation) | `{"gamma": "neg", "thr": 0.0, "entry": "15:45"}` | 0.69 | 8.30 |  | n/a |
| 3 | 2011-11-22..2013-11-11 | 2014-05-15..2014-11-13 | traded | `{"gamma": "low20", "thr": 0.0, "entry": "15:30"}` | -0.05 | 1.49 | 20 | -11.50 |
| 4 | 2012-05-18..2014-05-14 | 2014-11-14..2015-05-13 | stand aside (failed validation) | `{"gamma": "low20", "thr": 0.0, "entry": "15:30"}` | -0.16 | -0.57 |  | n/a |
| 5 | 2012-11-12..2014-11-13 | 2015-05-14..2015-11-05 | traded | `{"gamma": "low20", "thr": 0.0, "entry": "15:30"}` | -0.25 | 5.34 | 57 | -145.65 |
| 6 | 2013-05-15..2015-05-13 | 2015-11-06..2016-05-04 | stand aside (failed validation) | `{"gamma": "low20", "thr": 0.0, "entry": "15:30"}` | 0.75 | -2.56 |  | n/a |
| 7 | 2013-11-12..2015-11-05 | 2016-05-05..2016-10-27 | stand aside (failed validation) | `{"gamma": "low20", "thr": 0.25, "entry": "15:45"}` | 0.69 | -2.84 |  | n/a |
| 8 | 2014-05-15..2016-05-04 | 2016-10-28..2017-04-26 | stand aside (failed validation) | `{"gamma": "low20", "thr": 0.25, "entry": "15:45"}` | 0.26 | -1.53 |  | n/a |
| 9 | 2014-11-14..2016-10-27 | 2017-04-27..2017-10-19 | stand aside (failed validation) | `{"gamma": "low20", "thr": 0.25, "entry": "15:45"}` | 0.38 | -2.40 |  | n/a |
| 10 | 2015-05-14..2017-04-26 | 2017-10-20..2018-04-18 | stand aside (failed validation) | `{"gamma": "neg", "thr": 0.0, "entry": "15:30"}` | 0.17 | -13.45 |  | n/a |
| 11 | 2015-11-06..2017-10-19 | 2018-04-19..2018-10-10 | traded | `{"gamma": "low20", "thr": 0.0, "entry": "15:30"}` | -0.09 | 22.21 | 18 | 257.40 |
| 12 | 2016-05-05..2018-04-18 | 2018-10-11..2019-04-08 | traded | `{"gamma": "low20", "thr": 0.0, "entry": "15:30"}` | 1.50 | 14.30 | 50 | 399.50 |
| 13 | 2016-10-28..2018-10-10 | 2019-04-09..2019-10-02 | traded | `{"gamma": "low20", "thr": 0.0, "entry": "15:30"}` | 1.79 | 7.99 | 18 | 23.40 |
| 14 | 2017-04-27..2019-04-08 | 2019-10-03..2020-03-30 | traded | `{"gamma": "low20", "thr": 0.0, "entry": "15:30"}` | 1.84 | 1.30 | 26 | 1,381.80 |
| 15 | 2017-10-20..2019-10-02 | 2020-03-31..2020-09-23 | traded | `{"gamma": "low20", "thr": 0.0, "entry": "15:30"}` | 1.98 | 53.15 | 11 | -129.45 |
| 16 | 2018-04-19..2020-03-30 | 2020-09-24..2021-03-22 | stand aside (failed validation) | `{"gamma": "neg", "thr": 0.0, "entry": "15:30"}` | 1.27 | 25.80 |  | n/a |
| 17 | 2018-10-11..2020-09-23 | 2021-03-23..2021-09-14 | stand aside (failed validation) | `{"gamma": "neg", "thr": 0.0, "entry": "15:30"}` | 1.36 | -80.95 |  | n/a |
| 18 | 2019-04-09..2021-03-22 | 2021-09-15..2022-03-10 | stand aside (failed validation) | `{"gamma": "neg", "thr": 0.0, "entry": "15:30"}` | 1.00 | 27.18 |  | n/a |
| 19 | 2019-10-03..2021-09-14 | 2022-03-11..2022-09-05 | traded | `{"gamma": "low20", "thr": 0.25, "entry": "15:45"}` | 0.60 | 18.02 | 43 | 443.65 |
| 20 | 2020-03-31..2022-03-10 | 2022-09-06..2023-03-02 | stand aside (failed validation) | `{"gamma": "neg", "thr": 0.0, "entry": "15:30"}` | 0.01 | -0.41 |  | n/a |
| 21 | 2020-09-24..2022-09-05 | 2023-03-03..2023-08-25 | traded | `{"gamma": "low20", "thr": 0.25, "entry": "15:45"}` | 0.36 | 9.69 | 3 | -68.85 |
| 22 | 2021-03-23..2023-03-02 | 2023-08-28..2024-02-21 | stand aside (failed validation) | `{"gamma": "neg", "thr": 0.25, "entry": "15:45"}` | 1.13 | -7.78 |  | n/a |
| 23 | 2021-09-15..2023-08-25 | 2024-02-22..2024-08-16 | stand aside (failed validation) | `{"gamma": "low20", "thr": 0.25, "entry": "15:45"}` | 1.07 | -2.45 |  | n/a |
| 24 | 2022-03-11..2024-02-21 | 2024-08-19..2025-02-12 | stand aside (failed validation) | `{"gamma": "neg", "thr": 0.25, "entry": "15:45"}` | 0.74 | -86.95 |  | n/a |
| 25 | 2022-09-06..2024-08-16 | 2025-02-13..2025-08-08 | stand aside (failed validation) | `{"gamma": "low20", "thr": 0.0, "entry": "15:45"}` | 0.70 | -17.72 |  | n/a |

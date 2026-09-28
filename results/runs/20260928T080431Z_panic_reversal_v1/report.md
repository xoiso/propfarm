# panic_reversal@v1: **INCONCLUSIVE**

_Run 20260928T080431Z_panic_reversal_v1 | code 0f32448142af363e | data db95f4d5db35e3eb | research ['2010-06-08', '2025-08-28'] | vault from 2025-09-01_

## Hypothesis
Liquidity-provision reversal (Nagel 2012, 'Evaporating Liquidity', RFS; Campbell, Grossman & Wang 1993). Hypothesis: a large one-day selloff is partly forced selling; whoever buys from the sellers is paid a premium, and that premium is larger when markets are stressed (high volatility). So after a big down session, holding a long through the next Lucid day earns more than holding on a random day. Counter-view: in crashes momentum wins and the reversal buyer is run over (2008, 2020, 2022 losses). Rules: z = last completed session's return / its prior 20-session daily volatility. If z <= -k: long at the 18:00 reopen. side = both also shorts after z >= +k (the up-day mirror; the literature says it is weaker). vol = high: only when the prior 20-day volatility is above its 1-year median (the 'stress' condition). exit = 09:25 (the overnight part only) | flat (hold to the 16:44 Lucid flat). No stop (the Lucid daily loss limit is enforced inside every simulated eval). Ablation: k = 0 -> every day (long every day for side=long; for side=both, against yesterday's direction every day).

## Why it did not PASS
- oos t-stat 1.39 below PASS bar 2.0
- deflated Sharpe 0.22 below PASS bar 0.95
- min null percentile 0.91 below PASS bar 0.95
- lucid_pro_50k: expected $21 per eval (fee: list) at its best size (3 micros) - below the $150 bar
- lucid_pro_50k_owner: expected $-45 per eval (fee: list) at its best size (3 micros) - below the $150 bar

## Stitched walk-forward TEST (the only evidence that counts)
- trades 131 | win rate 54% | expectancy $62.08 | t 1.39 | PF 1.70
- gross $8,485.50 | costs $353.20 | NET $8,132.30
- cost stress x1.5: $60.73/trade
- folds: 26 total, 8 traded, 62% of traded profitable

## Back-to-back evals at 1 micro (INFORMATION under kill criteria v4 - a breach fails that eval only)
- lucid_pro_50k: BREACHED max loss hit intraday in eval #1 on 2021-03-04 | evals passed 0 of 1 started
- lucid_pro_50k_owner: BREACHED max loss hit intraday in eval #1 on 2021-03-04 | evals passed 0 of 1 started

## Eval readout (INFORMATION ONLY - economics; the verdict uses the hard constraint above)
- lucid_pro_50k: buying one eval after another through the test: 2 passed, 2 failed (median 42 trading days to pass) | starting on every 5th test day: pass 0% (median 82.00 trading days), fail 97%
- lucid_pro_50k_owner: buying one eval after another through the test: 0 passed, 2 failed | starting on every 5th test day: pass 0% (median 82.00 trading days), fail 97%

## Lucid eval gate: evals started every few test days, each must pass within the horizon (verdict under v4, information under v5)
- lucid_pro_50k: best size 12 micros -> pass 25%, fail 52%, median 19 trading days to pass (190 evals)
- lucid_pro_50k_owner: best size 4 micros -> pass 13%, fail 33%, median 45 trading days to pass (190 evals)

## Lucid money gate (v5, the verdict): expected $ per eval bought, bootstrapping the test days
- lucid_pro_50k: best size 3 micros (asap payouts) -> expected $20.83 per eval (fee list), pass 34%
- lucid_pro_50k_owner: best size 3 micros (cap payouts) -> expected $-45.07 per eval (fee list), pass 23%

## Null tests (share of random alternatives beaten)
- day_shuffle: 100%
- random_direction: 90%

## Robustness and multiple testing
- one-step parameter perturbations profitable in test: 70%
- deflated Sharpe vs 28 family evaluations ever run: 0.22
- PBO over the full grid (research period): 0.21
- ledger before this run: 4145 trials, 27 family evaluations

## Ablations (component removed -> test expectancy)
- without reversal_condition: $3.77/trade (868 trades, 8 folds) vs $62.08 with it
- without stress_filter: $26.81/trade (70 trades, 3 folds) vs $62.08 with it

## Regimes (stitched test)
| dimension | regime | trades | $/trade | t | PF |
|---|---|---|---|---|---|
| volatility | high | 66 | 101.26 | 1.26 | 2.07 |
| volatility | low | 19 | 110.04 | 1.15 | 2.32 |
| volatility | mid | 46 | -13.95 | -0.41 | 0.83 |
| trend_20d | down | 12 | 367.63 | 0.85 | 2.34 |
| trend_20d | range | 93 | 24.00 | 0.82 | 1.29 |
| trend_20d | up | 26 | 57.27 | 1.62 | 2.87 |
| session | asia | 130 | 63.42 | 1.41 | 1.71 |
| session | london | 1 | -112.70 | n/a | 0.00 |
| weekday | Monday | 31 | -18.86 | -0.41 | 0.80 |
| weekday | Sunday | 23 | 142.75 | 1.74 | 3.17 |
| weekday | Thursday | 28 | -9.68 | -0.09 | 0.93 |
| weekday | Tuesday | 24 | 296.52 | 1.69 | 12.63 |
| weekday | Wednesday | 25 | -56.46 | -1.16 | 0.50 |
| year | 2013 | 8 | -1.26 | -0.05 | 0.95 |
| year | 2017 | 7 | 3.16 | 0.20 | 1.24 |
| year | 2018 | 32 | -7.35 | -0.43 | 0.83 |
| year | 2019 | 9 | 132.91 | 1.81 | 5.26 |
| year | 2020 | 33 | -12.37 | -0.31 | 0.86 |
| year | 2021 | 5 | 40.60 | 0.16 | 1.22 |
| year | 2024 | 11 | 99.98 | 1.85 | 3.88 |
| year | 2025 | 26 | 240.94 | 1.15 | 2.16 |
| direction | long | 79 | 123.94 | 1.74 | 2.26 |
| direction | short | 52 | -31.90 | -1.25 | 0.58 |

## Walk-forward folds
| fold | train | test | action | pick | train t | val $/trade | test trades | test net |
|---|---|---|---|---|---|---|---|---|
| 0 | 2010-06-08..2012-05-17 | 2012-11-12..2013-05-14 | traded | `{"k": 2.0, "side": "both", "vol": "none", "exit": "flat"}` | 2.50 | 1.30 | 8 | -10.10 |
| 1 | 2010-12-01..2012-11-09 | 2013-05-15..2013-11-11 | stand aside (failed validation) | `{"k": 2.0, "side": "both", "vol": "none", "exit": "flat"}` | 2.05 | -1.26 |  | n/a |
| 2 | 2011-05-30..2013-05-14 | 2013-11-12..2014-05-14 | stand aside (failed validation) | `{"k": 2.0, "side": "both", "vol": "none", "exit": "09:25"}` | 2.15 | -2.24 |  | n/a |
| 3 | 2011-11-22..2013-11-11 | 2014-05-15..2014-11-13 | stand aside (failed validation) | `{"k": 1.0, "side": "long", "vol": "none", "exit": "09:25"}` | 1.59 | -2.52 |  | n/a |
| 4 | 2012-05-18..2014-05-14 | 2014-11-14..2015-05-13 | stand aside (failed validation) | `{"k": 1.0, "side": "long", "vol": "none", "exit": "09:25"}` | 0.83 | -1.20 |  | n/a |
| 5 | 2012-11-12..2014-11-13 | 2015-05-14..2015-11-05 | stand aside (failed validation) | `{"k": 1.0, "side": "long", "vol": "none", "exit": "09:25"}` | 0.31 | -1.08 |  | n/a |
| 6 | 2013-05-15..2015-05-13 | 2015-11-06..2016-05-04 | stand aside (failed validation) | `{"k": 1.5, "side": "long", "vol": "none", "exit": "flat"}` | 0.08 | -83.53 |  | n/a |
| 7 | 2013-11-12..2015-11-05 | 2016-05-05..2016-10-27 | stand aside (failed validation) | `{"k": 1.0, "side": "long", "vol": "high", "exit": "09:25"}` | -0.31 | -7.43 |  | n/a |
| 8 | 2014-05-15..2016-05-04 | 2016-10-28..2017-04-26 | stand aside (failed validation) | `{"k": 1.5, "side": "long", "vol": "none", "exit": "flat"}` | -0.11 | -0.27 |  | n/a |
| 9 | 2014-11-14..2016-10-27 | 2017-04-27..2017-10-19 | stand aside (failed validation) | `{"k": 1.5, "side": "long", "vol": "none", "exit": "flat"}` | -0.17 | 3.80 |  | n/a |
| 10 | 2015-05-14..2017-04-26 | 2017-10-20..2018-04-18 | traded | `{"k": 1.5, "side": "both", "vol": "none", "exit": "09:25"}` | -0.28 | 8.10 | 22 | 74.10 |
| 11 | 2015-11-06..2017-10-19 | 2018-04-19..2018-10-10 | traded | `{"k": 1.5, "side": "both", "vol": "none", "exit": "flat"}` | 1.83 | 40.89 | 17 | -287.15 |
| 12 | 2016-05-05..2018-04-18 | 2018-10-11..2019-04-08 | stand aside (failed validation) | `{"k": 1.5, "side": "both", "vol": "none", "exit": "flat"}` | 1.43 | -16.89 |  | n/a |
| 13 | 2016-10-28..2018-10-10 | 2019-04-09..2019-10-02 | traded | `{"k": 1.5, "side": "both", "vol": "high", "exit": "flat"}` | 1.36 | 30.82 | 9 | 1,196.20 |
| 14 | 2017-04-27..2019-04-08 | 2019-10-03..2020-03-30 | stand aside (failed validation) | `{"k": 1.0, "side": "long", "vol": "high", "exit": "flat"}` | 1.76 | 123.24 |  | n/a |
| 15 | 2017-10-20..2019-10-02 | 2020-03-31..2020-09-23 | traded | `{"k": 1.0, "side": "both", "vol": "high", "exit": "09:25"}` | 2.71 | 51.40 | 30 | 1.50 |
| 16 | 2018-04-19..2020-03-30 | 2020-09-24..2021-03-22 | traded | `{"k": 1.5, "side": "both", "vol": "high", "exit": "flat"}` | 3.30 | 187.25 | 8 | -206.60 |
| 17 | 2018-10-11..2020-09-23 | 2021-03-23..2021-09-14 | stand aside (failed validation) | `{"k": 1.5, "side": "both", "vol": "high", "exit": "flat"}` | 3.79 | -25.83 |  | n/a |
| 18 | 2019-04-09..2021-03-22 | 2021-09-15..2022-03-10 | stand aside (failed validation) | `{"k": 1.5, "side": "both", "vol": "high", "exit": "flat"}` | 3.42 | n/a |  | n/a |
| 19 | 2019-10-03..2021-09-14 | 2022-03-11..2022-09-05 | stand aside (failed validation) | `{"k": 1.5, "side": "both", "vol": "none", "exit": "flat"}` | 2.79 | -7.04 |  | n/a |
| 20 | 2020-03-31..2022-03-10 | 2022-09-06..2023-03-02 | stand aside (failed validation) | `{"k": 1.5, "side": "long", "vol": "none", "exit": "flat"}` | 1.41 | -18.58 |  | n/a |
| 21 | 2020-09-24..2022-09-05 | 2023-03-03..2023-08-25 | stand aside (failed validation) | `{"k": 1.5, "side": "long", "vol": "none", "exit": "flat"}` | 0.94 | 153.36 |  | n/a |
| 22 | 2021-03-23..2023-03-02 | 2023-08-28..2024-02-21 | stand aside (failed validation) | `{"k": 1.5, "side": "long", "vol": "none", "exit": "flat"}` | 0.73 | 49.20 |  | n/a |
| 23 | 2021-09-15..2023-08-25 | 2024-02-22..2024-08-16 | stand aside (failed validation) | `{"k": 1.5, "side": "long", "vol": "none", "exit": "flat"}` | 0.78 | 7.37 |  | n/a |
| 24 | 2022-03-11..2024-02-21 | 2024-08-19..2025-02-12 | traded | `{"k": 1.5, "side": "both", "vol": "none", "exit": "09:25"}` | 0.10 | 42.87 | 12 | 981.60 |
| 25 | 2022-09-06..2024-08-16 | 2025-02-13..2025-08-08 | traded | `{"k": 1.0, "side": "long", "vol": "none", "exit": "flat"}` | 0.66 | 52.99 | 25 | 6,382.75 |

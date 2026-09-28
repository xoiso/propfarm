# panic_reversal@v1: **FAIL**

_Run 20260928T080529Z_panic_reversal_v1 | code 0f32448142af363e | data 6e1877dd850847a9 | research ['2010-06-08', '2025-08-28'] | vault from 2025-09-01_

## Hypothesis
Liquidity-provision reversal (Nagel 2012, 'Evaporating Liquidity', RFS; Campbell, Grossman & Wang 1993). Hypothesis: a large one-day selloff is partly forced selling; whoever buys from the sellers is paid a premium, and that premium is larger when markets are stressed (high volatility). So after a big down session, holding a long through the next Lucid day earns more than holding on a random day. Counter-view: in crashes momentum wins and the reversal buyer is run over (2008, 2020, 2022 losses). Rules: z = last completed session's return / its prior 20-session daily volatility. If z <= -k: long at the 18:00 reopen. side = both also shorts after z >= +k (the up-day mirror; the literature says it is weaker). vol = high: only when the prior 20-day volatility is above its 1-year median (the 'stress' condition). exit = 09:25 (the overnight part only) | flat (hold to the 16:44 Lucid flat). No stop (the Lucid daily loss limit is enforced inside every simulated eval). Ablation: k = 0 -> every day (long every day for side=long; for side=both, against yesterday's direction every day).

## Why it FAILED
- stitched test t-stat 0.56 < 1.0
- null test 'day_shuffle': beats only 86% of random alternatives
- null test 'random_direction': beats only 76% of random alternatives
- only 25% of traded walk-forward folds profitable

## Stitched walk-forward TEST (the only evidence that counts)
- trades 132 | win rate 49% | expectancy $9.42 | t 0.56 | PF 1.20
- gross $1,796.25 | costs $552.52 | NET $1,243.72
- cost stress x1.5: $7.33/trade
- folds: 26 total, 8 traded, 25% of traded profitable

## Back-to-back evals at 1 micro (INFORMATION under kill criteria v4 - a breach fails that eval only)
- lucid_pro_50k: BREACHED max loss hit intraday in eval #1 on 2025-04-07 | evals passed 0 of 1 started
- lucid_pro_50k_owner: BREACHED max loss hit intraday in eval #1 on 2025-04-07 | evals passed 0 of 1 started

## Eval readout (INFORMATION ONLY - economics; the verdict uses the hard constraint above)
- lucid_pro_50k: buying one eval after another through the test: 0 passed, 1 failed | starting on every 5th test day: pass 1% (median 1,295.50 trading days), fail 54%
- lucid_pro_50k_owner: buying one eval after another through the test: 0 passed, 1 failed | starting on every 5th test day: pass 1% (median 1,295.50 trading days), fail 96%

## Lucid eval gate: evals started every few test days, each must pass within the horizon (verdict under v4, information under v5)
- lucid_pro_50k: best size 15 micros -> pass 12%, fail 62%, median 24 trading days to pass (190 evals)
- lucid_pro_50k_owner: best size 2 micros -> pass 6%, fail 7%, median 32 trading days to pass (190 evals)

## Lucid money gate (v5, the verdict): expected $ per eval bought, bootstrapping the test days
- lucid_pro_50k: best size 6 micros (asap payouts) -> expected $-49.61 per eval (fee list), pass 33%
- lucid_pro_50k_owner: best size 5 micros (asap payouts) -> expected $-117.32 per eval (fee list), pass 18%

## Null tests (share of random alternatives beaten)
- day_shuffle: 86%
- random_direction: 76%

## Robustness and multiple testing
- one-step parameter perturbations profitable in test: 58%
- deflated Sharpe vs 29 family evaluations ever run: 0.06
- PBO over the full grid (research period): 0.14
- ledger before this run: 4174 trials, 28 family evaluations

## Ablations (component removed -> test expectancy)
- without reversal_condition: $-0.24/trade (848 trades, 8 folds) vs $9.42 with it
- without stress_filter: $-0.22/trade (55 trades, 2 folds) vs $9.42 with it

## Regimes (stitched test)
| dimension | regime | trades | $/trade | t | PF |
|---|---|---|---|---|---|
| volatility | high | 50 | 24.79 | 0.62 | 1.34 |
| volatility | low | 44 | 4.95 | 0.32 | 1.18 |
| volatility | mid | 38 | -5.61 | -0.35 | 0.86 |
| trend_20d | down | 26 | 27.41 | 0.37 | 1.25 |
| trend_20d | range | 70 | 10.96 | 0.72 | 1.28 |
| trend_20d | up | 36 | -6.56 | -0.81 | 0.68 |
| session | asia | 131 | 9.59 | 0.57 | 1.20 |
| session | london | 1 | -12.95 | n/a | 0.00 |
| weekday | Friday | 1 | -12.95 | n/a | 0.00 |
| weekday | Monday | 23 | 1.45 | 0.05 | 1.03 |
| weekday | Sunday | 30 | 18.99 | 0.57 | 1.45 |
| weekday | Thursday | 34 | 15.49 | 0.38 | 1.28 |
| weekday | Tuesday | 28 | 36.56 | 1.52 | 2.60 |
| weekday | Wednesday | 16 | -56.04 | -0.89 | 0.39 |
| year | 2013 | 11 | -0.90 | -0.07 | 0.94 |
| year | 2014 | 20 | -10.45 | -1.16 | 0.49 |
| year | 2017 | 10 | -1.20 | -0.11 | 0.92 |
| year | 2018 | 31 | -8.31 | -0.60 | 0.75 |
| year | 2019 | 10 | -4.33 | -0.18 | 0.86 |
| year | 2020 | 28 | 101.05 | 1.57 | 2.55 |
| year | 2025 | 22 | -47.89 | -1.01 | 0.56 |
| direction | long | 84 | 7.04 | 0.30 | 1.12 |
| direction | short | 48 | 13.60 | 0.64 | 1.48 |

## Walk-forward folds
| fold | train | test | action | pick | train t | val $/trade | test trades | test net |
|---|---|---|---|---|---|---|---|---|
| 0 | 2010-06-08..2012-05-17 | 2012-11-12..2013-05-14 | stand aside (failed validation) | `{"k": 1.5, "side": "both", "vol": "none", "exit": "flat"}` | 1.78 | -21.86 |  | n/a |
| 1 | 2010-12-01..2012-11-09 | 2013-05-15..2013-11-11 | traded | `{"k": 2.0, "side": "both", "vol": "none", "exit": "flat"}` | 1.27 | 30.69 | 11 | -9.95 |
| 2 | 2011-05-30..2013-05-14 | 2013-11-12..2014-05-14 | stand aside (failed validation) | `{"k": 1.0, "side": "both", "vol": "none", "exit": "flat"}` | 1.78 | -13.56 |  | n/a |
| 3 | 2011-11-22..2013-11-11 | 2014-05-15..2014-11-13 | traded | `{"k": 1.0, "side": "long", "vol": "none", "exit": "09:25"}` | 3.24 | 0.02 | 20 | -209.00 |
| 4 | 2012-05-18..2014-05-14 | 2014-11-14..2015-05-13 | stand aside (failed validation) | `{"k": 1.0, "side": "long", "vol": "none", "exit": "09:25"}` | 1.90 | -10.45 |  | n/a |
| 5 | 2012-11-12..2014-11-13 | 2015-05-14..2015-11-05 | stand aside (failed validation) | `{"k": 1.5, "side": "both", "vol": "none", "exit": "flat"}` | 1.13 | -0.32 |  | n/a |
| 6 | 2013-05-15..2015-05-13 | 2015-11-06..2016-05-04 | stand aside (failed validation) | `{"k": 1.0, "side": "long", "vol": "none", "exit": "flat"}` | 0.90 | -49.27 |  | n/a |
| 7 | 2013-11-12..2015-11-05 | 2016-05-05..2016-10-27 | stand aside (failed validation) | `{"k": 1.0, "side": "long", "vol": "none", "exit": "09:25"}` | -0.25 | -7.61 |  | n/a |
| 8 | 2014-05-15..2016-05-04 | 2016-10-28..2017-04-26 | stand aside (failed validation) | `{"k": 1.0, "side": "long", "vol": "high", "exit": "09:25"}` | 0.03 | 50.17 |  | n/a |
| 9 | 2014-11-14..2016-10-27 | 2017-04-27..2017-10-19 | stand aside (failed validation) | `{"k": 1.5, "side": "both", "vol": "none", "exit": "09:25"}` | -0.20 | -9.68 |  | n/a |
| 10 | 2015-05-14..2017-04-26 | 2017-10-20..2018-04-18 | traded | `{"k": 1.5, "side": "both", "vol": "none", "exit": "09:25"}` | -0.31 | 9.65 | 28 | -28.85 |
| 11 | 2015-11-06..2017-10-19 | 2018-04-19..2018-10-10 | traded | `{"k": 1.5, "side": "both", "vol": "none", "exit": "flat"}` | 0.65 | 22.30 | 13 | -240.85 |
| 12 | 2016-05-05..2018-04-18 | 2018-10-11..2019-04-08 | stand aside (failed validation) | `{"k": 1.5, "side": "both", "vol": "none", "exit": "flat"}` | 0.83 | -18.53 |  | n/a |
| 13 | 2016-10-28..2018-10-10 | 2019-04-09..2019-10-02 | stand aside (failed validation) | `{"k": 1.0, "side": "long", "vol": "none", "exit": "09:25"}` | 1.15 | -1.04 |  | n/a |
| 14 | 2017-04-27..2019-04-08 | 2019-10-03..2020-03-30 | traded | `{"k": 1.5, "side": "both", "vol": "none", "exit": "09:25"}` | 0.95 | 44.39 | 33 | 2,122.03 |
| 15 | 2017-10-20..2019-10-02 | 2020-03-31..2020-09-23 | traded | `{"k": 1.5, "side": "both", "vol": "high", "exit": "09:25"}` | 1.92 | 133.85 | 5 | 664.00 |
| 16 | 2018-04-19..2020-03-30 | 2020-09-24..2021-03-22 | stand aside (failed validation) | `{"k": 2.0, "side": "both", "vol": "none", "exit": "09:25"}` | 2.05 | 112.88 |  | n/a |
| 17 | 2018-10-11..2020-09-23 | 2021-03-23..2021-09-14 | stand aside (failed validation) | `{"k": 2.0, "side": "both", "vol": "none", "exit": "09:25"}` | 2.40 | -7.95 |  | n/a |
| 18 | 2019-04-09..2021-03-22 | 2021-09-15..2022-03-10 | stand aside (failed validation) | `{"k": 1.0, "side": "both", "vol": "high", "exit": "flat"}` | 2.53 | n/a |  | n/a |
| 19 | 2019-10-03..2021-09-14 | 2022-03-11..2022-09-05 | stand aside (failed validation) | `{"k": 1.0, "side": "both", "vol": "high", "exit": "flat"}` | 2.14 | -14.04 |  | n/a |
| 20 | 2020-03-31..2022-03-10 | 2022-09-06..2023-03-02 | stand aside (failed validation) | `{"k": 1.0, "side": "long", "vol": "none", "exit": "09:25"}` | 1.33 | -50.45 |  | n/a |
| 21 | 2020-09-24..2022-09-05 | 2023-03-03..2023-08-25 | traded | `{"k": 1.0, "side": "both", "vol": "high", "exit": "09:25"}` | 0.33 | 44.01 | 0 | 0.00 |
| 22 | 2021-03-23..2023-03-02 | 2023-08-28..2024-02-21 | stand aside (failed validation) | `{"k": 1.0, "side": "both", "vol": "high", "exit": "09:25"}` | 0.73 | n/a |  | n/a |
| 23 | 2021-09-15..2023-08-25 | 2024-02-22..2024-08-16 | stand aside (failed validation) | `{"k": 1.0, "side": "both", "vol": "high", "exit": "09:25"}` | 0.73 | -4.67 |  | n/a |
| 24 | 2022-03-11..2024-02-21 | 2024-08-19..2025-02-12 | stand aside (failed validation) | `{"k": 1.0, "side": "both", "vol": "high", "exit": "09:25"}` | 0.35 | -12.15 |  | n/a |
| 25 | 2022-09-06..2024-08-16 | 2025-02-13..2025-08-08 | traded | `{"k": 1.0, "side": "long", "vol": "none", "exit": "09:25"}` | 0.39 | 13.59 | 22 | -1,053.65 |

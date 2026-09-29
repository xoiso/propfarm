# month_end_rebalance@v1: **FAIL**

_Run 20260928T222226Z_month_end_rebalance_v1 | code be13d3734a0dad5b | data db95f4d5db35e3eb | research ['2010-06-08', '2025-08-28'] | vault from 2025-09-01_

## Hypothesis
Month-end rebalancing flow (Harvey, Mazzoleni & Melone 2025). Hypothesis: in the last days of a month, fixed-weight funds sell stocks after stocks beat bonds that month and buy after stocks lagged; the price pressure pays the other side. So in the last `window` NYSE trading days of the month, holding the equity-index future AGAINST the month's stock-minus-bond performance (short after stocks outperformed, long after they lagged) earns more than holding on random days or in a random direction. Counter-view: the effect is published (2025) and may be arbitraged; the stock side alone is noisier than the paper's stock-minus-bond trade; month-end is also when other flows (window dressing, turn-of-month buying) hit. Signal: dev = stock weight of a 60/40 SPY/IEF mix (dividend-adjusted, rebalanced at the previous month's last close) minus 0.6, from the latest close BEFORE the session (no trade if that close is > 7 days old or the previous month has no close). Only sessions that are NYSE trading days (CME holiday sessions have no cash close and no rebalancing). Rules: |dev| >= min_dev, then: reversal = yes and the session is the FIRST NYSE session of a new month -> direction = +sign(dev of the finished month) (the pressure unwinds once rebalancing is done); otherwise, session among the last `window` NYSE days of its month -> direction = -sign(dev). Market order at the 18:00 reopen, held to the 16:44 Lucid flat (no stop; the Lucid daily loss limit applies in every simulated eval). Ablations: sig = none -> always long on the same days (keeps the min_dev filter: no flow direction); window = 23 -> the window signal on every NYSE day of the month (no month-end timing).

## Why it FAILED
- stitched test t-stat 0.83 < 1.0
- null test 'day_shuffle': beats only 80% of random alternatives
- null test 'random_direction': beats only 86% of random alternatives

## Stitched walk-forward TEST (the only evidence that counts)
- trades 348 | win rate 49% | expectancy $13.95 | t 0.83 | PF 1.16
- gross $5,791.00 | costs $938.10 | NET $4,852.90
- cost stress x1.5: $12.60/trade
- folds: 26 total, 14 traded, 50% of traded profitable

## Back-to-back evals at 1 micro (INFORMATION under kill criteria v4 - a breach fails that eval only)
- lucid_pro_50k: BREACHED max loss hit intraday in eval #1 on 2020-03-02 | evals passed 0 of 1 started
- lucid_pro_50k_owner: BREACHED max loss hit intraday in eval #1 on 2020-03-02 | evals passed 0 of 1 started

## Eval readout (INFORMATION ONLY - economics; the verdict uses the hard constraint above)
- lucid_pro_50k: buying one eval after another through the test: 3 passed, 3 failed (median 194 trading days to pass) | starting on every 5th test day: pass 16% (median 250.50 trading days), fail 79%
- lucid_pro_50k_owner: buying one eval after another through the test: 2 passed, 4 failed (median 270 trading days to pass) | starting on every 5th test day: pass 16% (median 250.50 trading days), fail 81%

## Lucid eval gate: evals started every few test days, each must pass within the horizon (verdict under v4, information under v5)
- lucid_pro_50k: best size 10 micros -> pass 26%, fail 59%, median 15 trading days to pass (341 evals)
- lucid_pro_50k_owner: best size 4 micros -> pass 10%, fail 46%, median 30 trading days to pass (341 evals)

## Lucid money gate (v5, the verdict): expected $ per eval bought, bootstrapping the test days
- lucid_pro_50k: best size 2 micros (asap payouts) -> expected $-0.89 per eval (fee list), pass 32%
- lucid_pro_50k_owner: best size 2 micros (asap payouts) -> expected $-50.91 per eval (fee list), pass 24%

## Null tests (share of random alternatives beaten)
- day_shuffle: 80%
- random_direction: 86%

## Robustness and multiple testing
- one-step parameter perturbations profitable in test: 57%
- deflated Sharpe vs 32 family evaluations ever run: 0.10
- PBO over the full grid (research period): 0.11
- ledger before this run: 4247 trials, 31 family evaluations

## Ablations (component removed -> test expectancy)
- without rebalance_signal: $-5.48/trade (348 trades, 14 folds) vs $13.95 with it
- without month_end_timing: $3.32/trade (1544 trades, 14 folds) vs $13.95 with it

## Regimes (stitched test)
| dimension | regime | trades | $/trade | t | PF |
|---|---|---|---|---|---|
| volatility | high | 134 | 26.80 | 0.77 | 1.22 |
| volatility | low | 116 | -7.13 | -0.29 | 0.91 |
| volatility | mid | 98 | 21.32 | 0.98 | 1.39 |
| trend_20d | down | 26 | 34.86 | 0.36 | 1.24 |
| trend_20d | range | 219 | 18.21 | 0.80 | 1.19 |
| trend_20d | up | 103 | -0.41 | -0.02 | 0.99 |
| session | asia | 348 | 13.95 | 0.83 | 1.16 |
| weekday | Monday | 60 | -42.45 | -1.03 | 0.66 |
| weekday | Sunday | 72 | 16.10 | 0.50 | 1.20 |
| weekday | Thursday | 73 | 10.29 | 0.26 | 1.11 |
| weekday | Tuesday | 71 | 37.92 | 1.15 | 1.59 |
| weekday | Wednesday | 72 | 38.84 | 0.93 | 1.44 |
| year | 2013 | 8 | -7.51 | -0.71 | 0.53 |
| year | 2014 | 10 | -30.05 | -2.14 | 0.17 |
| year | 2015 | 56 | -0.18 | -0.01 | 1.00 |
| year | 2016 | 38 | 9.69 | 0.62 | 1.34 |
| year | 2017 | 4 | 7.55 | 0.17 | 1.30 |
| year | 2018 | 11 | 26.66 | 0.43 | 1.44 |
| year | 2019 | 66 | -10.97 | -0.67 | 0.81 |
| year | 2020 | 17 | -8.76 | -0.07 | 0.96 |
| year | 2021 | 36 | -12.80 | -0.36 | 0.84 |
| year | 2022 | 36 | -21.62 | -0.24 | 0.90 |
| year | 2024 | 39 | 203.37 | 2.91 | 3.84 |
| year | 2025 | 27 | -47.72 | -0.48 | 0.77 |
| direction | long | 137 | 14.90 | 0.46 | 1.13 |
| direction | short | 211 | 13.33 | 0.73 | 1.18 |

## Walk-forward folds
| fold | train | test | action | pick | train t | val $/trade | test trades | test net |
|---|---|---|---|---|---|---|---|---|
| 0 | 2010-06-08..2012-05-17 | 2012-11-12..2013-05-14 | traded | `{"window": 3, "min_dev": 0.005, "reversal": "yes"}` | 1.23 | 7.65 | 8 | -60.10 |
| 1 | 2010-12-01..2012-11-09 | 2013-05-15..2013-11-11 | stand aside (failed validation) | `{"window": 5, "min_dev": 0.005, "reversal": "yes"}` | 2.27 | -10.53 |  | n/a |
| 2 | 2011-05-30..2013-05-14 | 2013-11-12..2014-05-14 | stand aside (failed validation) | `{"window": 5, "min_dev": 0.005, "reversal": "yes"}` | 1.89 | -0.45 |  | n/a |
| 3 | 2011-11-22..2013-11-11 | 2014-05-15..2014-11-13 | stand aside (failed validation) | `{"window": 3, "min_dev": 0.005, "reversal": "yes"}` | 1.40 | -7.62 |  | n/a |
| 4 | 2012-05-18..2014-05-14 | 2014-11-14..2015-05-13 | traded | `{"window": 5, "min_dev": 0.0, "reversal": "yes"}` | 0.87 | 19.56 | 35 | -531.00 |
| 5 | 2012-11-12..2014-11-13 | 2015-05-14..2015-11-05 | traded | `{"window": 3, "min_dev": 0.0, "reversal": "yes"}` | 2.22 | 1.83 | 24 | 51.20 |
| 6 | 2013-05-15..2015-05-13 | 2015-11-06..2016-05-04 | traded | `{"window": 3, "min_dev": 0.0, "reversal": "yes"}` | 1.19 | 2.13 | 24 | 247.95 |
| 7 | 2013-11-12..2015-11-05 | 2016-05-05..2016-10-27 | traded | `{"window": 3, "min_dev": 0.0, "reversal": "yes"}` | 0.99 | 10.33 | 21 | 289.80 |
| 8 | 2014-05-15..2016-05-04 | 2016-10-28..2017-04-26 | stand aside (failed validation) | `{"window": 5, "min_dev": 0.0, "reversal": "yes"}` | 1.03 | -4.06 |  | n/a |
| 9 | 2014-11-14..2016-10-27 | 2017-04-27..2017-10-19 | traded | `{"window": 3, "min_dev": 0.005, "reversal": "yes"}` | 0.92 | 16.55 | 4 | 30.20 |
| 10 | 2015-05-14..2017-04-26 | 2017-10-20..2018-04-18 | stand aside (failed validation) | `{"window": 5, "min_dev": 0.005, "reversal": "yes"}` | 1.30 | 14.80 |  | n/a |
| 11 | 2015-11-06..2017-10-19 | 2018-04-19..2018-10-10 | stand aside (failed validation) | `{"window": 3, "min_dev": 0.0, "reversal": "no"}` | 1.34 | -20.70 |  | n/a |
| 12 | 2016-05-05..2018-04-18 | 2018-10-11..2019-04-08 | traded | `{"window": 3, "min_dev": 0.0, "reversal": "yes"}` | 0.80 | 24.74 | 24 | -19.80 |
| 13 | 2016-10-28..2018-10-10 | 2019-04-09..2019-10-02 | traded | `{"window": 5, "min_dev": 0.0, "reversal": "yes"}` | 1.05 | 18.86 | 36 | 394.80 |
| 14 | 2017-04-27..2019-04-08 | 2019-10-03..2020-03-30 | traded | `{"window": 5, "min_dev": 0.0, "reversal": "yes"}` | 0.94 | 10.97 | 34 | -954.30 |
| 15 | 2017-10-20..2019-10-02 | 2020-03-31..2020-09-23 | stand aside (failed validation) | `{"window": 5, "min_dev": 0.0, "reversal": "yes"}` | 1.02 | -28.07 |  | n/a |
| 16 | 2018-04-19..2020-03-30 | 2020-09-24..2021-03-22 | stand aside (failed validation) | `{"window": 5, "min_dev": 0.005, "reversal": "no"}` | 0.83 | -115.30 |  | n/a |
| 17 | 2018-10-11..2020-09-23 | 2021-03-23..2021-09-14 | traded | `{"window": 5, "min_dev": 0.0, "reversal": "yes"}` | -0.11 | 99.95 | 36 | -460.70 |
| 18 | 2019-04-09..2021-03-22 | 2021-09-15..2022-03-10 | stand aside (failed validation) | `{"window": 5, "min_dev": 0.0, "reversal": "yes"}` | 0.67 | -12.80 |  | n/a |
| 19 | 2019-10-03..2021-09-14 | 2022-03-11..2022-09-05 | traded | `{"window": 5, "min_dev": 0.0, "reversal": "yes"}` | 0.44 | 63.72 | 36 | -778.20 |
| 20 | 2020-03-31..2022-03-10 | 2022-09-06..2023-03-02 | stand aside (failed validation) | `{"window": 3, "min_dev": 0.0, "reversal": "yes"}` | 1.95 | -46.01 |  | n/a |
| 21 | 2020-09-24..2022-09-05 | 2023-03-03..2023-08-25 | stand aside (failed validation) | `{"window": 3, "min_dev": 0.005, "reversal": "no"}` | 1.56 | -10.26 |  | n/a |
| 22 | 2021-03-23..2023-03-02 | 2023-08-28..2024-02-21 | stand aside (failed validation) | `{"window": 3, "min_dev": 0.005, "reversal": "no"}` | 1.06 | -107.95 |  | n/a |
| 23 | 2021-09-15..2023-08-25 | 2024-02-22..2024-08-16 | traded | `{"window": 3, "min_dev": 0.0, "reversal": "yes"}` | 1.09 | 69.22 | 24 | 4,301.20 |
| 24 | 2022-03-11..2024-02-21 | 2024-08-19..2025-02-12 | traded | `{"window": 3, "min_dev": 0.0, "reversal": "no"}` | 0.66 | 116.86 | 18 | 3,726.65 |
| 25 | 2022-09-06..2024-08-16 | 2025-02-13..2025-08-08 | traded | `{"window": 3, "min_dev": 0.0, "reversal": "yes"}` | 1.84 | 134.41 | 24 | -1,384.80 |

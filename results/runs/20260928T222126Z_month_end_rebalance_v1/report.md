# month_end_rebalance@v1: **FAIL**

_Run 20260928T222126Z_month_end_rebalance_v1 | code be13d3734a0dad5b | data 6e1877dd850847a9 | research ['2010-06-08', '2025-08-28'] | vault from 2025-09-01_

## Hypothesis
Month-end rebalancing flow (Harvey, Mazzoleni & Melone 2025). Hypothesis: in the last days of a month, fixed-weight funds sell stocks after stocks beat bonds that month and buy after stocks lagged; the price pressure pays the other side. So in the last `window` NYSE trading days of the month, holding the equity-index future AGAINST the month's stock-minus-bond performance (short after stocks outperformed, long after they lagged) earns more than holding on random days or in a random direction. Counter-view: the effect is published (2025) and may be arbitraged; the stock side alone is noisier than the paper's stock-minus-bond trade; month-end is also when other flows (window dressing, turn-of-month buying) hit. Signal: dev = stock weight of a 60/40 SPY/IEF mix (dividend-adjusted, rebalanced at the previous month's last close) minus 0.6, from the latest close BEFORE the session (no trade if that close is > 7 days old or the previous month has no close). Only sessions that are NYSE trading days (CME holiday sessions have no cash close and no rebalancing). Rules: |dev| >= min_dev, then: reversal = yes and the session is the FIRST NYSE session of a new month -> direction = +sign(dev of the finished month) (the pressure unwinds once rebalancing is done); otherwise, session among the last `window` NYSE days of its month -> direction = -sign(dev). Market order at the 18:00 reopen, held to the 16:44 Lucid flat (no stop; the Lucid daily loss limit applies in every simulated eval). Ablations: sig = none -> always long on the same days (keeps the min_dev filter: no flow direction); window = 23 -> the window signal on every NYSE day of the month (no month-end timing).

## Why it FAILED
- stitched test expectancy $-1.50/trade is not positive after costs
- stitched test t-stat -0.16 < 1.0
- loses money at 1.5x costs ($-3.60/trade)
- null test 'day_shuffle': beats only 63% of random alternatives
- null test 'random_direction': beats only 56% of random alternatives
- parameter spike: only 48% of one-step perturbations profitable in test
- only 36% of traded walk-forward folds profitable

## Stitched walk-forward TEST (the only evidence that counts)
- trades 301 | win rate 49% | expectancy $-1.50 | t -0.16 | PF 0.97
- gross $807.50 | costs $1,260.45 | NET $-452.95
- cost stress x1.5: $-3.60/trade
- folds: 26 total, 14 traded, 36% of traded profitable

## Back-to-back evals at 1 micro (INFORMATION under kill criteria v4 - a breach fails that eval only)
- lucid_pro_50k: BREACHED max loss hit intraday in eval #1 on 2021-03-26 | evals passed 0 of 1 started
- lucid_pro_50k_owner: BREACHED max loss hit intraday in eval #1 on 2021-03-26 | evals passed 0 of 1 started

## Eval readout (INFORMATION ONLY - economics; the verdict uses the hard constraint above)
- lucid_pro_50k: buying one eval after another through the test: 1 passed, 2 failed (median 686 trading days to pass) | starting on every 5th test day: pass 14% (median 507.00 trading days), fail 75%
- lucid_pro_50k_owner: buying one eval after another through the test: 1 passed, 2 failed (median 686 trading days to pass) | starting on every 5th test day: pass 14% (median 507.00 trading days), fail 75%

## Lucid eval gate: evals started every few test days, each must pass within the horizon (verdict under v4, information under v5)
- lucid_pro_50k: best size 15 micros -> pass 21%, fail 68%, median 15 trading days to pass (341 evals)
- lucid_pro_50k_owner: best size 6 micros -> pass 9%, fail 45%, median 47 trading days to pass (341 evals)

## Lucid money gate (v5, the verdict): expected $ per eval bought, bootstrapping the test days
- lucid_pro_50k: best size 4 micros (asap payouts) -> expected $-114.91 per eval (fee list), pass 23%
- lucid_pro_50k_owner: best size 3 micros (asap payouts) -> expected $-130.75 per eval (fee list), pass 17%

## Null tests (share of random alternatives beaten)
- day_shuffle: 63%
- random_direction: 56%

## Robustness and multiple testing
- one-step parameter perturbations profitable in test: 48%
- deflated Sharpe vs 31 family evaluations ever run: 0.01
- PBO over the full grid (research period): 0.36
- ledger before this run: 4229 trials, 30 family evaluations

## Ablations (component removed -> test expectancy)
- without rebalance_signal: $1.32/trade (301 trades, 14 folds) vs $-1.50 with it
- without month_end_timing: $-1.20/trade (1376 trades, 14 folds) vs $-1.50 with it

## Regimes (stitched test)
| dimension | regime | trades | $/trade | t | PF |
|---|---|---|---|---|---|
| volatility | high | 119 | 20.16 | 1.13 | 1.34 |
| volatility | low | 95 | -18.99 | -1.40 | 0.62 |
| volatility | mid | 87 | -12.05 | -0.87 | 0.76 |
| trend_20d | down | 18 | 48.51 | 0.92 | 1.77 |
| trend_20d | range | 181 | -0.92 | -0.07 | 0.98 |
| trend_20d | up | 102 | -11.36 | -1.15 | 0.72 |
| session | asia | 299 | -1.19 | -0.13 | 0.98 |
| session | london | 2 | -48.58 | -4.09 | 0.00 |
| weekday | Monday | 56 | -5.80 | -0.30 | 0.89 |
| weekday | Sunday | 56 | 9.82 | 0.60 | 1.27 |
| weekday | Thursday | 65 | -26.70 | -1.11 | 0.64 |
| weekday | Tuesday | 64 | 9.25 | 0.46 | 1.18 |
| weekday | Wednesday | 60 | 7.76 | 0.36 | 1.15 |
| year | 2013 | 19 | -16.50 | -2.34 | 0.26 |
| year | 2014 | 35 | -1.52 | -0.15 | 0.94 |
| year | 2015 | 32 | -3.16 | -0.21 | 0.91 |
| year | 2016 | 50 | 0.60 | 0.04 | 1.02 |
| year | 2017 | 6 | 1.84 | 0.12 | 1.14 |
| year | 2018 | 31 | 15.20 | 0.88 | 1.47 |
| year | 2019 | 9 | -19.48 | -0.63 | 0.57 |
| year | 2020 | 20 | -68.39 | -1.64 | 0.39 |
| year | 2021 | 15 | -47.70 | -1.75 | 0.29 |
| year | 2022 | 24 | -25.97 | -0.44 | 0.80 |
| year | 2024 | 33 | 68.24 | 1.85 | 2.36 |
| year | 2025 | 27 | 4.92 | 0.10 | 1.05 |
| direction | long | 101 | 8.00 | 0.41 | 1.13 |
| direction | short | 200 | -6.31 | -0.65 | 0.87 |

## Walk-forward folds
| fold | train | test | action | pick | train t | val $/trade | test trades | test net |
|---|---|---|---|---|---|---|---|---|
| 0 | 2010-06-08..2012-05-17 | 2012-11-12..2013-05-14 | traded | `{"window": 3, "min_dev": 0.005, "reversal": "yes"}` | 1.39 | 5.99 | 8 | -84.85 |
| 1 | 2010-12-01..2012-11-09 | 2013-05-15..2013-11-11 | stand aside (failed validation) | `{"window": 5, "min_dev": 0.005, "reversal": "yes"}` | 2.13 | -14.25 |  | n/a |
| 2 | 2011-05-30..2013-05-14 | 2013-11-12..2014-05-14 | traded | `{"window": 5, "min_dev": 0.0, "reversal": "yes"}` | 2.00 | 4.86 | 36 | -112.45 |
| 3 | 2011-11-22..2013-11-11 | 2014-05-15..2014-11-13 | stand aside (failed validation) | `{"window": 3, "min_dev": 0.0, "reversal": "yes"}` | 1.95 | -0.74 |  | n/a |
| 4 | 2012-05-18..2014-05-14 | 2014-11-14..2015-05-13 | traded | `{"window": 5, "min_dev": 0.0, "reversal": "yes"}` | 1.08 | 20.03 | 35 | -443.25 |
| 5 | 2012-11-12..2014-11-13 | 2015-05-14..2015-11-05 | stand aside (failed validation) | `{"window": 3, "min_dev": 0.0, "reversal": "yes"}` | 2.32 | -4.34 |  | n/a |
| 6 | 2013-05-15..2015-05-13 | 2015-11-06..2016-05-04 | traded | `{"window": 3, "min_dev": 0.0, "reversal": "yes"}` | 1.08 | 0.33 | 24 | 333.57 |
| 7 | 2013-11-12..2015-11-05 | 2016-05-05..2016-10-27 | traded | `{"window": 5, "min_dev": 0.0, "reversal": "yes"}` | 0.83 | 7.71 | 33 | -131.10 |
| 8 | 2014-05-15..2016-05-04 | 2016-10-28..2017-04-26 | stand aside (failed validation) | `{"window": 5, "min_dev": 0.0, "reversal": "yes"}` | 1.15 | -3.97 |  | n/a |
| 9 | 2014-11-14..2016-10-27 | 2017-04-27..2017-10-19 | traded | `{"window": 5, "min_dev": 0.005, "reversal": "yes"}` | 1.17 | 11.72 | 6 | 11.05 |
| 10 | 2015-05-14..2017-04-26 | 2017-10-20..2018-04-18 | stand aside (failed validation) | `{"window": 5, "min_dev": 0.005, "reversal": "yes"}` | 1.78 | 1.84 |  | n/a |
| 11 | 2015-11-06..2017-10-19 | 2018-04-19..2018-10-10 | traded | `{"window": 3, "min_dev": 0.0, "reversal": "yes"}` | 1.93 | 10.70 | 24 | 322.95 |
| 12 | 2016-05-05..2018-04-18 | 2018-10-11..2019-04-08 | traded | `{"window": 3, "min_dev": 0.005, "reversal": "yes"}` | 1.87 | 19.13 | 16 | -27.20 |
| 13 | 2016-10-28..2018-10-10 | 2019-04-09..2019-10-02 | stand aside (failed validation) | `{"window": 3, "min_dev": 0.005, "reversal": "yes"}` | 1.63 | -1.70 |  | n/a |
| 14 | 2017-04-27..2019-04-08 | 2019-10-03..2020-03-30 | stand aside (failed validation) | `{"window": 5, "min_dev": 0.005, "reversal": "yes"}` | 0.99 | -9.70 |  | n/a |
| 15 | 2017-10-20..2019-10-02 | 2020-03-31..2020-09-23 | traded | `{"window": 5, "min_dev": 0.005, "reversal": "no"}` | 0.76 | 30.31 | 20 | -1,367.75 |
| 16 | 2018-04-19..2020-03-30 | 2020-09-24..2021-03-22 | stand aside (failed validation) | `{"window": 5, "min_dev": 0.005, "reversal": "no"}` | 0.83 | -68.39 |  | n/a |
| 17 | 2018-10-11..2020-09-23 | 2021-03-23..2021-09-14 | traded | `{"window": 5, "min_dev": 0.005, "reversal": "no"}` | -0.14 | 36.00 | 15 | -715.50 |
| 18 | 2019-04-09..2021-03-22 | 2021-09-15..2022-03-10 | stand aside (failed validation) | `{"window": 5, "min_dev": 0.0, "reversal": "no"}` | 0.25 | -20.49 |  | n/a |
| 19 | 2019-10-03..2021-09-14 | 2022-03-11..2022-09-05 | traded | `{"window": 3, "min_dev": 0.0, "reversal": "yes"}` | 0.15 | 108.38 | 24 | -623.30 |
| 20 | 2020-03-31..2022-03-10 | 2022-09-06..2023-03-02 | stand aside (failed validation) | `{"window": 3, "min_dev": 0.0, "reversal": "yes"}` | 2.12 | -25.97 |  | n/a |
| 21 | 2020-09-24..2022-09-05 | 2023-03-03..2023-08-25 | stand aside (failed validation) | `{"window": 3, "min_dev": 0.005, "reversal": "no"}` | 1.84 | -43.92 |  | n/a |
| 22 | 2021-03-23..2023-03-02 | 2023-08-28..2024-02-21 | stand aside (failed validation) | `{"window": 3, "min_dev": 0.005, "reversal": "no"}` | 0.98 | -40.57 |  | n/a |
| 23 | 2021-09-15..2023-08-25 | 2024-02-22..2024-08-16 | traded | `{"window": 3, "min_dev": 0.0, "reversal": "no"}` | 1.00 | 33.86 | 18 | 579.40 |
| 24 | 2022-03-11..2024-02-21 | 2024-08-19..2025-02-12 | traded | `{"window": 3, "min_dev": 0.0, "reversal": "no"}` | 0.29 | 32.19 | 18 | 1,825.03 |
| 25 | 2022-09-06..2024-08-16 | 2025-02-13..2025-08-08 | traded | `{"window": 3, "min_dev": 0.0, "reversal": "yes"}` | 1.06 | 65.25 | 24 | -19.55 |

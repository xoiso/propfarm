# month_end_rebalance@v1: **FAIL**

_Run 20260928T222311Z_month_end_rebalance_v1 | code be13d3734a0dad5b | data 90aa78d913f0a729 | research ['2017-07-11', '2025-08-28'] | vault from 2025-09-01_

## Hypothesis
Month-end rebalancing flow (Harvey, Mazzoleni & Melone 2025). Hypothesis: in the last days of a month, fixed-weight funds sell stocks after stocks beat bonds that month and buy after stocks lagged; the price pressure pays the other side. So in the last `window` NYSE trading days of the month, holding the equity-index future AGAINST the month's stock-minus-bond performance (short after stocks outperformed, long after they lagged) earns more than holding on random days or in a random direction. Counter-view: the effect is published (2025) and may be arbitraged; the stock side alone is noisier than the paper's stock-minus-bond trade; month-end is also when other flows (window dressing, turn-of-month buying) hit. Signal: dev = stock weight of a 60/40 SPY/IEF mix (dividend-adjusted, rebalanced at the previous month's last close) minus 0.6, from the latest close BEFORE the session (no trade if that close is > 7 days old or the previous month has no close). Only sessions that are NYSE trading days (CME holiday sessions have no cash close and no rebalancing). Rules: |dev| >= min_dev, then: reversal = yes and the session is the FIRST NYSE session of a new month -> direction = +sign(dev of the finished month) (the pressure unwinds once rebalancing is done); otherwise, session among the last `window` NYSE days of its month -> direction = -sign(dev). Market order at the 18:00 reopen, held to the 16:44 Lucid flat (no stop; the Lucid daily loss limit applies in every simulated eval). Ablations: sig = none -> always long on the same days (keeps the min_dev filter: no flow direction); window = 23 -> the window signal on every NYSE day of the month (no month-end timing).

## Why it FAILED
- stitched test expectancy $-8.24/trade is not positive after costs
- stitched test t-stat -0.64 < 1.0
- loses money at 1.5x costs ($-9.83/trade)
- null test 'day_shuffle': beats only 34% of random alternatives
- null test 'random_direction': beats only 39% of random alternatives
- parameter spike: only 44% of one-step perturbations profitable in test
- only 33% of traded walk-forward folds profitable

## Stitched walk-forward TEST (the only evidence that counts)
- trades 125 | win rate 48% | expectancy $-8.24 | t -0.64 | PF 0.86
- gross $-630.50 | costs $399.25 | NET $-1,029.75
- cost stress x1.5: $-9.83/trade
- folds: 12 total, 6 traded, 33% of traded profitable

## Back-to-back evals at 1 micro (INFORMATION under kill criteria v4 - a breach fails that eval only)
- lucid_pro_50k: BREACHED max loss hit intraday in eval #1 on 2024-07-29 | evals passed 0 of 1 started
- lucid_pro_50k_owner: BREACHED max loss hit intraday in eval #1 on 2024-07-29 | evals passed 0 of 1 started

## Eval readout (INFORMATION ONLY - economics; the verdict uses the hard constraint above)
- lucid_pro_50k: buying one eval after another through the test: 0 passed, 1 failed | starting on every 5th test day: pass 0% (median n/a trading days), fail 22%
- lucid_pro_50k_owner: buying one eval after another through the test: 0 passed, 1 failed | starting on every 5th test day: pass 0% (median n/a trading days), fail 22%

## Lucid eval gate: evals started every few test days, each must pass within the horizon (verdict under v4, information under v5)
- lucid_pro_50k: best size 15 micros -> pass 22%, fail 78%, median 16 trading days to pass (132 evals)
- lucid_pro_50k_owner: best size 6 micros -> pass 5%, fail 80%, median 41 trading days to pass (132 evals)

## Lucid money gate (v5, the verdict): expected $ per eval bought, bootstrapping the test days
- lucid_pro_50k: best size 5 micros (asap payouts) -> expected $-154.60 per eval (fee list), pass 18%
- lucid_pro_50k_owner: best size 4 micros (asap payouts) -> expected $-168.48 per eval (fee list), pass 12%

## Null tests (share of random alternatives beaten)
- day_shuffle: 34%
- random_direction: 39%

## Robustness and multiple testing
- one-step parameter perturbations profitable in test: 44%
- deflated Sharpe vs 33 family evaluations ever run: 0.00
- PBO over the full grid (research period): 0.31
- ledger before this run: 4262 trials, 32 family evaluations

## Ablations (component removed -> test expectancy)
- without rebalance_signal: $-11.47/trade (125 trades, 6 folds) vs $-8.24 with it
- without month_end_timing: $-2.05/trade (652 trades, 6 folds) vs $-8.24 with it

## Regimes (stitched test)
| dimension | regime | trades | $/trade | t | PF |
|---|---|---|---|---|---|
| volatility | high | 29 | -35.01 | -1.17 | 0.58 |
| volatility | low | 55 | 3.96 | 0.22 | 1.08 |
| volatility | mid | 41 | -5.66 | -0.25 | 0.90 |
| trend_20d | down | 13 | 14.30 | 0.37 | 1.29 |
| trend_20d | range | 87 | -21.80 | -1.47 | 0.66 |
| trend_20d | up | 25 | 27.23 | 0.83 | 1.68 |
| session | asia | 125 | -8.24 | -0.64 | 0.86 |
| weekday | Monday | 22 | -11.20 | -0.38 | 0.82 |
| weekday | Sunday | 22 | -1.17 | -0.05 | 0.97 |
| weekday | Thursday | 25 | -35.07 | -1.04 | 0.55 |
| weekday | Tuesday | 27 | 12.74 | 0.51 | 1.28 |
| weekday | Wednesday | 29 | -7.76 | -0.26 | 0.88 |
| year | 2020 | 5 | 24.75 | 0.52 | 2.30 |
| year | 2021 | 35 | 1.19 | 0.04 | 1.02 |
| year | 2022 | 23 | -41.03 | -1.36 | 0.49 |
| year | 2023 | 24 | -2.00 | -0.11 | 0.95 |
| year | 2024 | 23 | -9.05 | -0.30 | 0.84 |
| year | 2025 | 15 | 0.30 | 0.01 | 1.01 |
| direction | long | 38 | -25.10 | -1.20 | 0.61 |
| direction | short | 87 | -0.87 | -0.05 | 0.98 |

## Walk-forward folds
| fold | train | test | action | pick | train t | val $/trade | test trades | test net |
|---|---|---|---|---|---|---|---|---|
| 0 | 2017-07-11..2019-06-24 | 2019-12-18..2020-06-15 | stand aside (failed validation) | `{"window": 5, "min_dev": 0.005, "reversal": "no"}` | 0.38 | -1.35 |  | n/a |
| 1 | 2018-01-05..2019-12-17 | 2020-06-16..2020-12-08 | stand aside (failed validation) | `{"window": 5, "min_dev": 0.0, "reversal": "no"}` | 0.38 | -31.54 |  | n/a |
| 2 | 2018-07-03..2020-06-15 | 2020-12-09..2021-06-04 | traded | `{"window": 5, "min_dev": 0.005, "reversal": "no"}` | -0.30 | 12.53 | 23 | 380.15 |
| 3 | 2018-12-27..2020-12-08 | 2021-06-07..2021-11-29 | traded | `{"window": 3, "min_dev": 0.0, "reversal": "no"}` | -0.27 | 68.63 | 17 | -214.65 |
| 4 | 2019-06-25..2021-06-04 | 2021-11-30..2022-05-26 | stand aside (failed validation) | `{"window": 3, "min_dev": 0.0, "reversal": "yes"}` | 1.10 | -4.55 |  | n/a |
| 5 | 2019-12-18..2021-11-29 | 2022-05-27..2022-11-18 | traded | `{"window": 3, "min_dev": 0.0, "reversal": "yes"}` | 1.02 | 73.37 | 23 | -943.60 |
| 6 | 2020-06-16..2022-05-26 | 2022-11-21..2023-05-17 | stand aside (failed validation) | `{"window": 3, "min_dev": 0.0, "reversal": "yes"}` | 2.75 | -41.03 |  | n/a |
| 7 | 2020-12-09..2022-11-18 | 2023-05-18..2023-11-09 | traded | `{"window": 3, "min_dev": 0.0, "reversal": "yes"}` | 1.66 | 31.82 | 24 | -48.05 |
| 8 | 2021-06-07..2023-05-17 | 2023-11-10..2024-05-08 | stand aside (failed validation) | `{"window": 3, "min_dev": 0.0, "reversal": "yes"}` | 0.92 | -2.00 |  | n/a |
| 9 | 2021-11-30..2023-11-09 | 2024-05-09..2024-10-31 | traded | `{"window": 3, "min_dev": 0.0, "reversal": "yes"}` | 1.10 | 17.09 | 23 | -208.10 |
| 10 | 2022-05-27..2024-05-08 | 2024-11-01..2025-04-30 | stand aside (failed validation) | `{"window": 3, "min_dev": 0.0, "reversal": "yes"}` | 0.15 | -9.05 |  | n/a |
| 11 | 2022-11-21..2024-10-31 | 2025-05-01..2025-08-28 | traded | `{"window": 3, "min_dev": 0.0, "reversal": "yes"}` | 0.77 | 29.25 | 15 | 4.50 |

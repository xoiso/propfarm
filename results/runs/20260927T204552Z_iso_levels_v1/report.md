# iso_levels@v1: **FAIL**

_Run 20260927T204552Z_iso_levels_v1 | code e2c7603ef5ceb291 | data db95f4d5db35e3eb | research ['2010-06-08', '2025-08-28'] | vault from 2025-09-01_

## Hypothesis
iso_levels - mechanical translation of Iso's OWN rule answers (his notes 2026-09-11 .. 2026-09-19), designed and frozen 2026-09-27 before any test of it. The earlier sweep_reclaim family (FAIL 2026-09-26) used a liquidity-SWEEP reading and fixed-bar pivots; this one follows his later, fuller answers. Hypothesis (Iso): price respects levels it has avoided. When price comes back to a respected swing level and starts moving off it, entering WITH price (break of the prior bar) toward the next untaken swing (the liquidity) gives trades of R:R >= 1-2 with enough winners to be profitable, best in the direction of the higher-timeframe trend. Counter-view: 'respected levels' are folklore; returns to old levels are coin flips and the break entry chases. Rules (his words -> formal; [fill] = a number he did not give, chosen before any test): - Swing (his): a low price spikes into but doesn't stay at; it counts once price reclaims k x ATR(14) above it, no bar-count limit -> causal ATR zigzag on 30m bars. k = 1 or 2 [fill: grid]. - Respected level (his): untouched for 20 bars after it formed (counted from the bar that confirmed the swing). 'Touch' = within 0.25 x ATR of the level [fill]. Touched inside those 20 bars, or traded through ever -> dead. - Levels and target swings confirmed more than 1,840 bars ago (8 weeks of 30m bars = his 7-8 week working window) are forgotten [fill]. - Setup: the first return to a respected level (a bar's low within 0.25 ATR above a support, not below it). - Entry (his): with price, once it is moving off the level: a 30m bar (the touch bar or one of the next 4 [fill]) closes up while holding the level -> buy-stop 1 tick above its high, live for the next 30 one-minute bars (a minute without trades has no bar, so rarely a little longer than 30 minutes). Mirror for shorts. Every order from one level shares an OCO group: at most one trade per level. - 'Missed the good move already' (his disqualifier) is carried by his minimum R:R: with R:R >= 1 the entry cannot be past the midpoint between stop and target. Plus a sanity cap: entry at most 2 x ATR from the level [fill; a 1-ATR cap was tried first and rejected before any P&L was seen: the rejection bar off the level itself spans ~1 ATR, so it removed 85% of valid triggers - counts only, scratchpad funnel 2026-09-27]. - Stop (his): beyond the respected level: level - max(0.1 ATR, 2 ticks) [fill: buffer]. - Target (his): the liquidity - nearest untaken confirmed swing high above the entry (swing low below for shorts), 1 tick before it. No such swing -> no trade. Minimum R:R (his): 1 or 2 (grid). Risk >= 4 ticks. No partials, no moving the target (his 2026-09-11 decision): every trade ends at stop, target or the Lucid flat. - Bias (grid): 'htf' = only in the higher-timeframe direction: 1h structure (last two swing lows AND last two swing highs rising = up, both falling = down, else none; swings with the same k), unless the 1h is 'shaky' (his: no net displacement over his ~7-8 week 1h window -> |last - first close| of the last 800 closed 1h bars < 1/3 of their high-low range [fill]); then the 4h structure. 'none' = his branch (b): trade the level whichever way it points, regardless of the higher timeframe. - Any hours (his). The engine enforces Lucid: flat at 16:44 ET, no entries 16:44-18:00. - Not modelled: the news filter (no calendar yet), the daily profit-target stop, partial exits. Higher-timeframe bars are used only once CLOSED; swings only from the bar that confirms them.

## Why it FAILED
- stitched test expectancy $-6.88/trade is not positive after costs
- stitched test t-stat -0.69 < 1.0
- loses money at 1.5x costs ($-8.50/trade)
- null test 'day_shuffle': beats only 26% of random alternatives
- null test 'random_direction': beats only 18% of random alternatives
- null test 'time_shift': beats only 38% of random alternatives
- parameter spike: only 48% of one-step perturbations profitable in test
- only 29% of traded walk-forward folds profitable

## Stitched walk-forward TEST (the only evidence that counts)
- trades 110 | win rate 29% | expectancy $-6.88 | t -0.69 | PF 0.83
- gross $-398.50 | costs $357.75 | NET $-756.25
- cost stress x1.5: $-8.50/trade
- folds: 26 total, 7 traded, 29% of traded profitable

## Back-to-back evals at 1 micro (INFORMATION under kill criteria v4 - a breach fails that eval only)
- lucid_pro_50k: no breach | evals passed 0 of 1 started
- lucid_pro_50k_owner: no breach | evals passed 0 of 1 started

## Eval readout (INFORMATION ONLY - economics; the verdict uses the hard constraint above)
- lucid_pro_50k: buying one eval after another through the test: 0 passed, 0 failed | starting on every 5th test day: pass 0% (median n/a trading days), fail 0%
- lucid_pro_50k_owner: buying one eval after another through the test: 0 passed, 0 failed | starting on every 5th test day: pass 0% (median n/a trading days), fail 0%

## Lucid eval gate (v4): evals started every few test days, each must pass within the horizon
- lucid_pro_50k: best size 30 micros -> pass 30%, fail 59%, median 14 trading days to pass (165 evals)
- lucid_pro_50k_owner: best size 6 micros -> pass 5%, fail 21%, median 32 trading days to pass (165 evals)

## Null tests (share of random alternatives beaten)
- day_shuffle: 26%
- random_direction: 18%
- time_shift: 38%

## Robustness and multiple testing
- one-step parameter perturbations profitable in test: 48%
- deflated Sharpe vs 19 family evaluations ever run: 0.01
- PBO over the full grid (research period): 0.29
- ledger before this run: 1729 trials, 18 family evaluations

## Ablations (component removed -> test expectancy)
- without htf_bias: $8.12/trade (42 trades, 2 folds) vs $-6.88 with it
- without respected_rule: $-9.32/trade (279 trades, 7 folds) vs $-6.88 with it
- without rr_minimum: $5.53/trade (183 trades, 7 folds) vs $-6.88 with it
- without chase_cap: $-7.18/trade (110 trades, 7 folds) vs $-6.88 with it

## Regimes (stitched test)
| dimension | regime | trades | $/trade | t | PF |
|---|---|---|---|---|---|
| volatility | high | 49 | 2.31 | 0.14 | 1.06 |
| volatility | low | 24 | -14.16 | -0.76 | 0.68 |
| volatility | mid | 37 | -14.31 | -0.85 | 0.65 |
| trend_20d | down | 5 | -52.30 | -1.73 | 0.02 |
| trend_20d | range | 86 | -0.86 | -0.07 | 0.98 |
| trend_20d | up | 19 | -22.16 | -1.36 | 0.41 |
| session | asia | 40 | -24.59 | -1.53 | 0.50 |
| session | london | 14 | 1.19 | 0.03 | 1.02 |
| session | ny | 56 | 3.76 | 0.28 | 1.12 |
| weekday | Friday | 11 | -32.61 | -1.81 | 0.29 |
| weekday | Monday | 18 | 3.84 | 0.20 | 1.14 |
| weekday | Sunday | 9 | -4.64 | -0.12 | 0.90 |
| weekday | Thursday | 21 | 12.81 | 0.44 | 1.35 |
| weekday | Tuesday | 21 | -4.91 | -0.19 | 0.88 |
| weekday | Wednesday | 30 | -19.69 | -1.09 | 0.54 |
| year | 2013 | 3 | 25.47 | 4.19 | inf |
| year | 2014 | 5 | 14.50 | 0.79 | 3.15 |
| year | 2015 | 27 | -12.01 | -1.75 | 0.41 |
| year | 2019 | 27 | 18.26 | 0.89 | 1.65 |
| year | 2020 | 21 | -43.21 | -2.37 | 0.26 |
| year | 2021 | 8 | 37.93 | 0.55 | 1.70 |
| year | 2023 | 7 | -14.31 | -0.31 | 0.74 |
| year | 2024 | 8 | -49.79 | -0.79 | 0.48 |
| year | 2025 | 4 | 7.11 | 0.10 | 1.13 |
| direction | long | 34 | -5.83 | -0.27 | 0.88 |
| direction | short | 76 | -7.34 | -0.67 | 0.79 |

## Walk-forward folds
| fold | train | test | action | pick | train t | val $/trade | test trades | test net |
|---|---|---|---|---|---|---|---|---|
| 0 | 2010-06-08..2012-05-17 | 2012-11-12..2013-05-14 | stand aside (failed validation) | `{"k": 2.0, "bias": "htf", "min_rr": 1.0}` | -0.11 | -4.97 |  | n/a |
| 1 | 2010-12-01..2012-11-09 | 2013-05-15..2013-11-11 | stand aside (failed validation) | `{"k": 1.0, "bias": "none", "min_rr": 2.0}` | 0.17 | -10.03 |  | n/a |
| 2 | 2011-05-30..2013-05-14 | 2013-11-12..2014-05-14 | traded | `{"k": 2.0, "bias": "htf", "min_rr": 1.0}` | -0.05 | 2.35 | 8 | 148.90 |
| 3 | 2011-11-22..2013-11-11 | 2014-05-15..2014-11-13 | stand aside (failed validation) | `{"k": 1.0, "bias": "none", "min_rr": 1.0}` | 0.08 | -5.68 |  | n/a |
| 4 | 2012-05-18..2014-05-14 | 2014-11-14..2015-05-13 | stand aside (failed validation) | `{"k": 2.0, "bias": "none", "min_rr": 1.0}` | 0.19 | -6.52 |  | n/a |
| 5 | 2012-11-12..2014-11-13 | 2015-05-14..2015-11-05 | traded | `{"k": 2.0, "bias": "none", "min_rr": 1.0}` | -1.15 | 0.90 | 27 | -324.15 |
| 6 | 2013-05-15..2015-05-13 | 2015-11-06..2016-05-04 | stand aside (failed validation) | `{"k": 2.0, "bias": "none", "min_rr": 1.0}` | 0.14 | -12.01 |  | n/a |
| 7 | 2013-11-12..2015-11-05 | 2016-05-05..2016-10-27 | stand aside (failed validation) | `{"k": 1.0, "bias": "none", "min_rr": 1.0}` | -0.74 | -13.06 |  | n/a |
| 8 | 2014-05-15..2016-05-04 | 2016-10-28..2017-04-26 | stand aside (failed validation) | `{"k": 1.0, "bias": "none", "min_rr": 1.0}` | -1.78 | -4.97 |  | n/a |
| 9 | 2014-11-14..2016-10-27 | 2017-04-27..2017-10-19 | stand aside (failed validation) | `{"k": 2.0, "bias": "htf", "min_rr": 1.0}` | -1.45 | -1.39 |  | n/a |
| 10 | 2015-05-14..2017-04-26 | 2017-10-20..2018-04-18 | stand aside (failed validation) | `{"k": 2.0, "bias": "none", "min_rr": 1.0}` | -1.01 | -12.94 |  | n/a |
| 11 | 2015-11-06..2017-10-19 | 2018-04-19..2018-10-10 | stand aside (failed validation) | `{"k": 2.0, "bias": "none", "min_rr": 2.0}` | -0.80 | -12.74 |  | n/a |
| 12 | 2016-05-05..2018-04-18 | 2018-10-11..2019-04-08 | stand aside (failed validation) | `{"k": 2.0, "bias": "none", "min_rr": 2.0}` | -0.41 | -2.54 |  | n/a |
| 13 | 2016-10-28..2018-10-10 | 2019-04-09..2019-10-02 | traded | `{"k": 2.0, "bias": "none", "min_rr": 2.0}` | -0.64 | 19.16 | 20 | 588.50 |
| 14 | 2017-04-27..2019-04-08 | 2019-10-03..2020-03-30 | traded | `{"k": 2.0, "bias": "none", "min_rr": 2.0}` | -0.48 | 29.42 | 15 | -199.00 |
| 15 | 2017-10-20..2019-10-02 | 2020-03-31..2020-09-23 | stand aside (failed validation) | `{"k": 2.0, "bias": "none", "min_rr": 2.0}` | 0.68 | -13.27 |  | n/a |
| 16 | 2018-04-19..2020-03-30 | 2020-09-24..2021-03-22 | traded | `{"k": 1.0, "bias": "none", "min_rr": 2.0}` | 1.22 | 35.27 | 21 | -500.45 |
| 17 | 2018-10-11..2020-09-23 | 2021-03-23..2021-09-14 | stand aside (failed validation) | `{"k": 1.0, "bias": "none", "min_rr": 2.0}` | 1.47 | -23.83 |  | n/a |
| 18 | 2019-04-09..2021-03-22 | 2021-09-15..2022-03-10 | stand aside (failed validation) | `{"k": 1.0, "bias": "none", "min_rr": 1.0}` | 1.82 | -37.56 |  | n/a |
| 19 | 2019-10-03..2021-09-14 | 2022-03-11..2022-09-05 | stand aside (failed validation) | `{"k": 1.0, "bias": "none", "min_rr": 1.0}` | 0.42 | -72.73 |  | n/a |
| 20 | 2020-03-31..2022-03-10 | 2022-09-06..2023-03-02 | stand aside (failed validation) | `{"k": 1.0, "bias": "htf", "min_rr": 1.0}` | -0.80 | -31.34 |  | n/a |
| 21 | 2020-09-24..2022-09-05 | 2023-03-03..2023-08-25 | traded | `{"k": 1.0, "bias": "htf", "min_rr": 1.0}` | -1.69 | 60.96 | 7 | -100.15 |
| 22 | 2021-03-23..2023-03-02 | 2023-08-28..2024-02-21 | stand aside (failed validation) | `{"k": 1.0, "bias": "htf", "min_rr": 1.0}` | -0.80 | -14.31 |  | n/a |
| 23 | 2021-09-15..2023-08-25 | 2024-02-22..2024-08-16 | stand aside (failed validation) | `{"k": 1.0, "bias": "none", "min_rr": 2.0}` | -0.54 | -6.12 |  | n/a |
| 24 | 2022-03-11..2024-02-21 | 2024-08-19..2025-02-12 | traded | `{"k": 1.0, "bias": "none", "min_rr": 2.0}` | 0.76 | 21.76 | 12 | -369.90 |
| 25 | 2022-09-06..2024-08-16 | 2025-02-13..2025-08-08 | stand aside (failed validation) | `{"k": 1.0, "bias": "none", "min_rr": 2.0}` | 1.08 | -30.82 |  | n/a |

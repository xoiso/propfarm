# gamma_momentum@v1: **FAIL**

_Run 20260929T034958Z_gamma_momentum_v1 | code e45aec806a24601b | data 90aa78d913f0a729 | research ['2017-07-11', '2025-08-28'] | vault from 2025-09-01_

## Hypothesis
Negative-gamma intraday momentum (Baltussen, Da, Lammers & Martens 2021). Hypothesis: on sessions that follow a day when S&P option dealers were short gamma, the move from the previous 16:00 cash close to `entry` continues into the 16:00 close, because dealers' hedging trades in the same direction. Rules (NYSE sessions only): gamma = neg -> the latest published GEX (dated before the session) is below 0 | low20 -> it is in the lowest 20% of its previous year (no trade if the latest GEX is > 7 days old). r = last price before `entry` / previous NYSE session's cash close (16:00, or its last bar on an early-close day) - 1; |r| >= thr x sigma (thr 0 = any move). Trade sign(r) with a market order at `entry` (15:30 = the paper's last half hour | 15:45), exit at 16:00. No stop (the Lucid daily loss limit applies in every simulated eval). Skipped: early-close days (no bar at `entry`). Ablation: gamma = any -> the same rule on every session with GEX available (the unconditional momentum that failed before; the filter must beat it).

## Why it FAILED
- stitched test expectancy $-5.04/trade is not positive after costs
- stitched test t-stat -1.20 < 1.0
- loses money at 1.5x costs ($-6.52/trade)
- null test 'day_shuffle': beats only 22% of random alternatives
- null test 'random_direction': beats only 32% of random alternatives
- parameter spike: only 0% of one-step perturbations profitable in test
- only 0% of traded walk-forward folds profitable

## Stitched walk-forward TEST (the only evidence that counts)
- trades 69 | win rate 45% | expectancy $-5.04 | t -1.20 | PF 0.69
- gross $-144.50 | costs $203.55 | NET $-348.05
- cost stress x1.5: $-6.52/trade
- folds: 12 total, 2 traded, 0% of traded profitable

## Back-to-back evals at 1 micro (INFORMATION under kill criteria v4 - a breach fails that eval only)
- lucid_pro_50k: no breach | evals passed 0 of 1 started
- lucid_pro_50k_owner: no breach | evals passed 0 of 1 started

## Eval readout (INFORMATION ONLY - economics; the verdict uses the hard constraint above)
- lucid_pro_50k: buying one eval after another through the test: 0 passed, 0 failed | starting on every 5th test day: pass 0% (median n/a trading days), fail 0%
- lucid_pro_50k_owner: buying one eval after another through the test: 0 passed, 0 failed | starting on every 5th test day: pass 0% (median n/a trading days), fail 0%

## Lucid eval gate: evals started every few test days, each must pass within the horizon (verdict under v4, information under v5)
- lucid_pro_50k: best size 40 micros -> pass 3%, fail 92%, median 9 trading days to pass (39 evals)
- lucid_pro_50k_owner: best size 1 micros -> pass 0%, fail 0% (39 evals)

## Lucid money gate (v5, the verdict): expected $ per eval bought, bootstrapping the test days
- lucid_pro_50k: best size 40 micros (asap payouts) -> expected $-159.82 per eval (fee list), pass 19%
- lucid_pro_50k_owner: best size 25 micros (asap payouts) -> expected $-169.50 per eval (fee list), pass 11%

## Null tests (share of random alternatives beaten)
- day_shuffle: 22%
- random_direction: 32%

## Robustness and multiple testing
- one-step parameter perturbations profitable in test: 0%
- deflated Sharpe vs 41 family evaluations ever run: 0.00
- PBO over the full grid (research period): 0.10
- ledger before this run: 5828 trials, 40 family evaluations

## Ablations (component removed -> test expectancy)
- without gamma_filter: $-2.86/trade (214 trades, 2 folds) vs $-5.04 with it

## Regimes (stitched test)
| dimension | regime | trades | $/trade | t | PF |
|---|---|---|---|---|---|
| volatility | high | 31 | 0.23 | 0.03 | 1.01 |
| volatility | low | 2 | -13.45 | -0.82 | 0.10 |
| volatility | mid | 36 | -9.12 | -1.72 | 0.44 |
| trend_20d | down | 17 | -6.51 | -0.74 | 0.63 |
| trend_20d | range | 51 | -4.87 | -0.99 | 0.70 |
| trend_20d | up | 1 | 11.05 | n/a | inf |
| session | ny | 69 | -5.04 | -1.20 | 0.69 |
| weekday | Friday | 17 | -2.27 | -0.27 | 0.86 |
| weekday | Monday | 12 | 5.09 | 0.74 | 1.70 |
| weekday | Thursday | 14 | -6.70 | -0.79 | 0.57 |
| weekday | Tuesday | 14 | -3.74 | -0.41 | 0.75 |
| weekday | Wednesday | 12 | -18.70 | -1.35 | 0.35 |
| year | 2020 | 15 | -9.18 | -1.33 | 0.40 |
| year | 2022 | 54 | -3.89 | -0.77 | 0.77 |
| direction | long | 31 | -1.26 | -0.22 | 0.90 |
| direction | short | 38 | -8.13 | -1.34 | 0.57 |

## Walk-forward folds
| fold | train | test | action | pick | train t | val $/trade | test trades | test net |
|---|---|---|---|---|---|---|---|---|
| 0 | 2017-07-11..2019-06-24 | 2019-12-18..2020-06-15 | stand aside (failed validation) | `{"gamma": "low20", "thr": 0.25, "entry": "15:30"}` | -0.20 | -2.78 |  | n/a |
| 1 | 2018-01-05..2019-12-17 | 2020-06-16..2020-12-08 | traded | `{"gamma": "low20", "thr": 0.25, "entry": "15:30"}` | -0.16 | 6.97 | 15 | -137.75 |
| 2 | 2018-07-03..2020-06-15 | 2020-12-09..2021-06-04 | stand aside (failed validation) | `{"gamma": "neg", "thr": 0.0, "entry": "15:30"}` | 0.59 | -2.25 |  | n/a |
| 3 | 2018-12-27..2020-12-08 | 2021-06-07..2021-11-29 | stand aside (failed validation) | `{"gamma": "neg", "thr": 0.25, "entry": "15:45"}` | 0.71 | -5.02 |  | n/a |
| 4 | 2019-06-25..2021-06-04 | 2021-11-30..2022-05-26 | stand aside (failed validation) | `{"gamma": "neg", "thr": 0.0, "entry": "15:30"}` | 1.02 | -19.37 |  | n/a |
| 5 | 2019-12-18..2021-11-29 | 2022-05-27..2022-11-18 | traded | `{"gamma": "neg", "thr": 0.0, "entry": "15:30"}` | 0.77 | 16.05 | 54 | -210.30 |
| 6 | 2020-06-16..2022-05-26 | 2022-11-21..2023-05-17 | stand aside (failed validation) | `{"gamma": "neg", "thr": 0.0, "entry": "15:30"}` | 1.70 | -3.89 |  | n/a |
| 7 | 2020-12-09..2022-11-18 | 2023-05-18..2023-11-09 | stand aside (failed validation) | `{"gamma": "neg", "thr": 0.0, "entry": "15:30"}` | 1.00 | -1.82 |  | n/a |
| 8 | 2021-06-07..2023-05-17 | 2023-11-10..2024-05-08 | stand aside (failed validation) | `{"gamma": "low20", "thr": 0.0, "entry": "15:45"}` | 1.11 | -4.84 |  | n/a |
| 9 | 2021-11-30..2023-11-09 | 2024-05-09..2024-10-31 | stand aside (failed validation) | `{"gamma": "low20", "thr": 0.0, "entry": "15:45"}` | 1.08 | 1.99 |  | n/a |
| 10 | 2022-05-27..2024-05-08 | 2024-11-01..2025-04-30 | stand aside (failed validation) | `{"gamma": "low20", "thr": 0.0, "entry": "15:45"}` | -1.25 | -10.28 |  | n/a |
| 11 | 2022-11-21..2024-10-31 | 2025-05-01..2025-08-28 | stand aside (no variant with enough train trades) | `""` | n/a | n/a |  | n/a |

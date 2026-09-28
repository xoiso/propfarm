# panic_reversal@v1: **FAIL**

_Run 20260928T080623Z_panic_reversal_v1 | code 0f32448142af363e | data 90aa78d913f0a729 | research ['2017-07-11', '2025-08-28'] | vault from 2025-09-01_

## Hypothesis
Liquidity-provision reversal (Nagel 2012, 'Evaporating Liquidity', RFS; Campbell, Grossman & Wang 1993). Hypothesis: a large one-day selloff is partly forced selling; whoever buys from the sellers is paid a premium, and that premium is larger when markets are stressed (high volatility). So after a big down session, holding a long through the next Lucid day earns more than holding on a random day. Counter-view: in crashes momentum wins and the reversal buyer is run over (2008, 2020, 2022 losses). Rules: z = last completed session's return / its prior 20-session daily volatility. If z <= -k: long at the 18:00 reopen. side = both also shorts after z >= +k (the up-day mirror; the literature says it is weaker). vol = high: only when the prior 20-day volatility is above its 1-year median (the 'stress' condition). exit = 09:25 (the overnight part only) | flat (hold to the 16:44 Lucid flat). No stop (the Lucid daily loss limit is enforced inside every simulated eval). Ablation: k = 0 -> every day (long every day for side=long; for side=both, against yesterday's direction every day).

## Why it FAILED
- stitched test expectancy $-10.25/trade is not positive after costs
- stitched test t-stat -0.69 < 1.0
- loses money at 1.5x costs ($-11.84/trade)
- null test 'day_shuffle': beats only 27% of random alternatives
- null test 'random_direction': beats only 30% of random alternatives
- only 20% of traded walk-forward folds profitable

## Stitched walk-forward TEST (the only evidence that counts)
- trades 87 | win rate 52% | expectancy $-10.25 | t -0.69 | PF 0.80
- gross $-614.00 | costs $277.40 | NET $-891.40
- cost stress x1.5: $-11.84/trade
- folds: 12 total, 5 traded, 20% of traded profitable

## Back-to-back evals at 1 micro (INFORMATION under kill criteria v4 - a breach fails that eval only)
- lucid_pro_50k: no breach | evals passed 0 of 1 started
- lucid_pro_50k_owner: no breach | evals passed 0 of 1 started

## Eval readout (INFORMATION ONLY - economics; the verdict uses the hard constraint above)
- lucid_pro_50k: buying one eval after another through the test: 0 passed, 0 failed | starting on every 5th test day: pass 0% (median n/a trading days), fail 0%
- lucid_pro_50k_owner: buying one eval after another through the test: 0 passed, 0 failed | starting on every 5th test day: pass 0% (median n/a trading days), fail 0%

## Lucid eval gate: evals started every few test days, each must pass within the horizon (verdict under v4, information under v5)
- lucid_pro_50k: best size 25 micros -> pass 22%, fail 73%, median 15 trading days to pass (115 evals)
- lucid_pro_50k_owner: best size 8 micros -> pass 4%, fail 58%, median 48 trading days to pass (115 evals)

## Lucid money gate (v5, the verdict): expected $ per eval bought, bootstrapping the test days
- lucid_pro_50k: best size 8 micros (asap payouts) -> expected $-87.01 per eval (fee list), pass 28%
- lucid_pro_50k_owner: best size 8 micros (asap payouts) -> expected $-125.31 per eval (fee list), pass 16%

## Null tests (share of random alternatives beaten)
- day_shuffle: 27%
- random_direction: 30%

## Robustness and multiple testing
- one-step parameter perturbations profitable in test: 54%
- deflated Sharpe vs 30 family evaluations ever run: 0.00
- PBO over the full grid (research period): 0.53
- ledger before this run: 4202 trials, 29 family evaluations

## Ablations (component removed -> test expectancy)
- without reversal_condition: $0.74/trade (511 trades, 5 folds) vs $-10.25 with it
- without stress_filter: $-22.91/trade (35 trades, 2 folds) vs $-10.25 with it

## Regimes (stitched test)
| dimension | regime | trades | $/trade | t | PF |
|---|---|---|---|---|---|
| volatility | high | 55 | -17.44 | -0.80 | 0.73 |
| volatility | low | 12 | -17.41 | -1.22 | 0.37 |
| volatility | mid | 20 | 13.83 | 0.60 | 1.52 |
| trend_20d | down | 24 | -1.76 | -0.05 | 0.97 |
| trend_20d | range | 53 | -6.46 | -0.39 | 0.84 |
| trend_20d | up | 10 | -50.65 | -1.46 | 0.25 |
| session | asia | 87 | -10.25 | -0.69 | 0.80 |
| weekday | Monday | 16 | 19.44 | 0.76 | 1.64 |
| weekday | Sunday | 22 | -45.08 | -1.75 | 0.22 |
| weekday | Thursday | 13 | -30.68 | -0.54 | 0.63 |
| weekday | Tuesday | 15 | 55.13 | 3.20 | 21.83 |
| weekday | Wednesday | 21 | -30.43 | -0.88 | 0.58 |
| year | 2019 | 1 | 23.80 | n/a | inf |
| year | 2020 | 34 | -12.60 | -0.45 | 0.80 |
| year | 2021 | 3 | 32.47 | 1.48 | 21.72 |
| year | 2022 | 40 | 5.69 | 0.36 | 1.18 |
| year | 2024 | 9 | -90.20 | -1.42 | 0.20 |
| direction | long | 60 | -13.96 | -0.68 | 0.76 |
| direction | short | 27 | -2.00 | -0.13 | 0.94 |

## Walk-forward folds
| fold | train | test | action | pick | train t | val $/trade | test trades | test net |
|---|---|---|---|---|---|---|---|---|
| 0 | 2017-07-11..2019-06-24 | 2019-12-18..2020-06-15 | traded | `{"k": 1.0, "side": "long", "vol": "none", "exit": "09:25"}` | 1.86 | 14.66 | 27 | -363.40 |
| 1 | 2018-01-05..2019-12-17 | 2020-06-16..2020-12-08 | traded | `{"k": 1.5, "side": "both", "vol": "high", "exit": "09:25"}` | 2.06 | 67.83 | 8 | -41.10 |
| 2 | 2018-07-03..2020-06-15 | 2020-12-09..2021-06-04 | stand aside (failed validation) | `{"k": 1.5, "side": "both", "vol": "high", "exit": "09:25"}` | 1.75 | -5.14 |  | n/a |
| 3 | 2018-12-27..2020-12-08 | 2021-06-07..2021-11-29 | stand aside (failed validation) | `{"k": 1.5, "side": "both", "vol": "none", "exit": "09:25"}` | 1.33 | -10.66 |  | n/a |
| 4 | 2019-06-25..2021-06-04 | 2021-11-30..2022-05-26 | traded | `{"k": 1.5, "side": "both", "vol": "none", "exit": "09:25"}` | 0.95 | 21.52 | 24 | 404.70 |
| 5 | 2019-12-18..2021-11-29 | 2022-05-27..2022-11-18 | traded | `{"k": 1.5, "side": "both", "vol": "none", "exit": "09:25"}` | 1.30 | 16.86 | 19 | -79.80 |
| 6 | 2020-06-16..2022-05-26 | 2022-11-21..2023-05-17 | stand aside (failed validation) | `{"k": 1.0, "side": "long", "vol": "none", "exit": "09:25"}` | 1.56 | -1.09 |  | n/a |
| 7 | 2020-12-09..2022-11-18 | 2023-05-18..2023-11-09 | stand aside (failed validation) | `{"k": 1.0, "side": "long", "vol": "none", "exit": "09:25"}` | 1.06 | -9.25 |  | n/a |
| 8 | 2021-06-07..2023-05-17 | 2023-11-10..2024-05-08 | stand aside (failed validation) | `{"k": 1.0, "side": "both", "vol": "none", "exit": "09:25"}` | 0.83 | -0.04 |  | n/a |
| 9 | 2021-11-30..2023-11-09 | 2024-05-09..2024-10-31 | traded | `{"k": 1.5, "side": "both", "vol": "high", "exit": "09:25"}` | 0.76 | 9.97 | 9 | -811.80 |
| 10 | 2022-05-27..2024-05-08 | 2024-11-01..2025-04-30 | stand aside (failed validation) | `{"k": 1.0, "side": "both", "vol": "none", "exit": "09:25"}` | 0.17 | -38.12 |  | n/a |
| 11 | 2022-11-21..2024-10-31 | 2025-05-01..2025-08-28 | stand aside (failed validation) | `{"k": 1.0, "side": "long", "vol": "none", "exit": "flat"}` | -0.81 | -5.39 |  | n/a |

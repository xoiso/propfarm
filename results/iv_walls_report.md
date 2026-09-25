# Research report: iv_walls

Variants tried: **72**. Selected on TRAIN only by t-stat: `{'z': 2.0, 'lookback': 10, 'stop_sigma': 0.15, 'target': 'r1', 'session': 'rth'}`

| slice | from | to | days |
|---|---|---|---|
| train | 2025-09-02 | 2026-05-13 | 180 |
| val | 2026-05-14 | 2026-07-07 | 39 |
| oos | 2026-07-08 | 2026-08-31 | 39 |

| metric | train | validation | OUT-OF-SAMPLE |
|---|---|---|---|
| trades | 34 | 3 | 2 |
| win_rate | 0.647 | 0.667 | 0.500 |
| avg_R | 0.285 | 0.307 | -0.024 |
| expectancy_usd | 21.447 | 65.800 | -7.200 |
| profit_factor | 2.003 | 4.421 | 0.857 |
| net_pnl | 729 | 197 | -14.400 |
| costs | 74.800 | 6.600 | 4.400 |
| sharpe | 2.154 | 2.524 | -0.272 |
| max_dd_usd | 168 | 57.700 | 101 |
| sqn | 1.752 | 0.456 | -0.024 |
| t_stat | 1.874 | 0.989 | -0.077 |
| trades_per_day | 0.189 | 0.077 | 0.051 |

## Selection-bias checks
- Deflated Sharpe (train, 72 trials): **0.065** (probability the edge is real; want > 0.95)
- PBO (CSCV, train+val): **0.409** (0.5 = coin flip; want <= 0.20)

## Random-entry baseline (OOS, same stops and reward:risk, random time + direction)
- Random mean $/trade: 2.113; strategy OOS $/trade: -7.200
- Strategy beats **0.280** of random runs (want > 0.95)

## Lucid 50K Flex eval (1 MNQ contract)
- eval_rolling_full: pass 0.000, fail 0.000, unfinished 1.000, median days to pass nan (258 evals)
- eval_rolling_oos: pass 0.000, fail 0.000, unfinished 1.000, median days to pass nan (39 evals)
- eval_mc_trainval: pass 0.000, fail 0.000, unfinished 1.000, median days to pass nan (3000 evals)

## Quality gates (spec)
| gate | value | pass |
|---|---|---|
| oos_profit_factor | 0.857 | NO |
| oos_sharpe | -0.272 | NO |
| oos_max_dd_pct | 0.002 | yes |
| oos_trades | 2 | NO |
| pbo | 0.409 | NO |

**VERDICT: FAIL**

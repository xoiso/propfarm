# Research report: sweep_reclaim

Variants tried: **48**. Selected on TRAIN only by t-stat: `{'pivot_k': 3, 'reclaim_atr': 0.25, 'target_r': 2.0, 'use_bias': False, 'session': 'all'}`

| slice | from | to | days |
|---|---|---|---|
| train | 2025-09-02 | 2026-05-13 | 180 |
| val | 2026-05-14 | 2026-07-07 | 39 |
| oos | 2026-07-08 | 2026-08-31 | 39 |

| metric | train | validation | OUT-OF-SAMPLE |
|---|---|---|---|
| trades | 428 | 112 | 110 |
| win_rate | 0.393 | 0.348 | 0.264 |
| avg_R | 0.075 | -0.060 | -0.319 |
| expectancy_usd | 6.182 | -9.825 | -49.186 |
| profit_factor | 1.100 | 0.910 | 0.580 |
| net_pnl | 2,646 | -1,100 | -5,410 |
| costs | 942 | 246 | 242 |
| sharpe | 1.019 | -1.223 | -4.958 |
| max_dd_usd | 1,442 | 2,235 | 5,384 |
| sqn | 1.136 | -0.478 | -2.793 |
| t_stat | 0.751 | -0.391 | -2.236 |
| trades_per_day | 2.378 | 2.872 | 2.821 |

## Selection-bias checks
- Deflated Sharpe (train, 48 trials): **0.209** (probability the edge is real; want > 0.95)
- PBO (CSCV, train+val): **0.837** (0.5 = coin flip; want <= 0.20)

## Random-entry baseline (OOS, same stops and reward:risk, random time + direction)
- Random mean $/trade: -0.030; strategy OOS $/trade: -49.186
- Strategy beats **0.000** of random runs (want > 0.95)

## Lucid 50K Flex eval (1 MNQ contract)
- eval_rolling_full: pass 0.512, fail 0.430, unfinished 0.058, median days to pass 97.000 (258 evals)
- eval_rolling_oos: pass 0.000, fail 0.615, unfinished 0.385, median days to pass nan (39 evals)
- eval_mc_trainval: pass 0.249, fail 0.707, unfinished 0.044, median days to pass 57.000 (3000 evals)

## Quality gates (spec)
| gate | value | pass |
|---|---|---|
| oos_profit_factor | 0.580 | NO |
| oos_sharpe | -4.958 | NO |
| oos_max_dd_pct | 0.108 | NO |
| oos_trades | 110 | yes |
| pbo | 0.837 | NO |

**VERDICT: FAIL**

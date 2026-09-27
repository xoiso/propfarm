# Vault confirmation: breakout_basket_2026_09 - **NOT CONFIRMED**

_Vault 2025-09-01..2026-08-31 (259 trading days) | definition 101ce3a3f362f306 | opened 2026-09-27T05:32:04+00:00 - ONE look_

## Hypothesis
Since about 2021 (0DTE options, dealer-gamma hedging, retail flows) NQ intraday breakouts continue more often than they reverse. Three independently designed breakout families - orb v2, noise_area v1, nr_breakout v1 - each showed a weak, positive, non-significant walk-forward edge concentrated in 2021-2024 (and nr_breakout lost in 2012-2020). Traded together (1 micro each, all Lucid rules) the basket should be steadier than any one of them. The idea was formed AFTER seeing those results, so only the untouched vault (2025-09-01 onward) can test it.

## Checks (all must hold)
- NO  daily t-stat >= 2.0
- NO  net > 0
- OK  lucid_pro_50k: eval pass rate >= 40% at best size
- NO  lucid_pro_50k: at least as many evals passed as failed
- NO  lucid_pro_50k_owner: eval pass rate >= 40% at best size
- NO  lucid_pro_50k_owner: at least as many evals passed as failed

## Basket (1 micro per component, all Lucid rules)
- trades 250 | net $-1,518.50 | daily t -0.28 | annualised Sharpe -0.27 | max drawdown $-7,362.50 | worst day $-785.20

## Lucid eval gate on the vault year (1 live components; size = micros PER component)
- lucid_pro_50k: best size 2 micros each -> pass 48%, fail 52% (40 evals)
- lucid_pro_50k_owner: best size 2 micros each -> pass 28%, fail 72% (40 evals)

## Components
- orb@v2: trade | pick {"or_min": 30, "until": "12:00", "stop": "or", "target": "none", "exit": "15:55", "trail": "none", "vol": "none"} | train t 2.77 | validation $17.69/trade | VAULT: 250 trades, $-1,518.50 net, $-6.07/trade, daily t -0.28
- noise_area@v1: stand aside (failed validation) | pick {"lookback": 10, "mult": 1.5, "check": 30, "stop": "half", "vol": "skip_high"} | train t 2.95 | validation $-44.72/trade
- nr_breakout@v1: stand aside (failed validation) | pick {"n": 4, "inside": false, "or_min": 30, "trail": "none"} | train t 2.20 | validation $-53.57/trade

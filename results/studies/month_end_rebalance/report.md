# month_end_rebalance@v1 — result (2026-09-28)

Frozen before the SPY/IEF data existed here (spec 865db85efcf81416, `results/prereg/month_end_rebalance@v1.json`).
Hypothesis: Harvey, Mazzoleni & Melone 2025 month-end rebalancing flow, equity side only (Lucid has no Treasuries).
Pre-run check (says nothing about returns): our fixed NYSE calendar matches every Yahoo SPY trading date 2010-2025.

## Verdicts (kill criteria v5, walk-forward stitched test windows)
| market | test trades | $/trade | t | nulls (day_shuffle / random_direction) | money gate $/eval | verdict |
|---|---|---|---|---|---|---|
| ESX (primary: pension equity is mostly S&P) | 301 | -1.50 | -0.16 | 63% / 56% | -115 | FAIL |
| MNQX | 348 | +13.95 | 0.83 | 80% / 86% | -1 | FAIL |
| RTYX (2017+) | 125 | -8.24 | -0.64 | 34% / 39% | -155 | FAIL |

Candidate rule (PASS on one + positive on the other two): not met. On ES the flow signal subtracted value out of
sample (always long on the same days: +$1.32/trade vs -$1.50 with the signal). Family retired.

## Post-hoc, descriptive only (not a test; nothing is selected from it) — `legs_posthoc.json`
Full research period, variant window 5 / min_dev 0 / unwind yes: the month-end window leg (mostly SHORT, since stocks
usually beat bonds) nets +$5.80/trade on ES (t 1.11, 912 trades), +$10.60 on NQ (t 1.21), +$1.67 on RTY (t 0.31);
the first-of-month unwind leg +$13 (t 1.03), +$30 (t 1.39), +$14 (t 0.97). Same sign as the paper, far too weak to
trade on the stock side alone - the paper's Sharpe ~1 lives in the stock-MINUS-bond spread, which Lucid can't trade.

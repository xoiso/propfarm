# Order-flow pilot — protocol (frozen before any look at the relationship)

Written 2026-09-27, before any feature was compared with any future price. Its sha256 is recorded in
`results/ledger/trials.jsonl` (stage `exploration`); the run script refuses to start if this file changed.
Status: EXPLORATION. It is not a strategy test and gives no family verdict. All 24 tests below are logged as
trials so later multiple-testing controls count them.

## Question
Does knowing who is buying vs selling (aggressor flow) or how the top of the book is stacked predict
NQ over the next 1-30 minutes strongly enough to pay MNQ costs?

## Data (all before the vault; vault days >= 2025-09-01 are filtered out before anything is computed)
- Study A, aggressor flow: `NQ_FLOW` (Databento trades, aggressor side), RTH days 2025-06-02 .. 2025-08-29 (~63 days).
- Study B, top-of-book: `NQ_BBO` (Databento bbo-1m snapshots), RTH days 2010-06-07 .. 2025-08-29 (~3,800 days).
- Prices: `MNQX` 1m (the traded series). Front contract only (both stores are front-contract matched).

## Timing (no look-ahead)
- A feature for bar t uses only trades inside bar t (and earlier bars) / the book snapshot at the end of bar t.
- Forward return R_h(t) = open[t+1+h] - open[t+1], in points: enter at the next bar's open, hold h minutes.
- Eligible signal bars: RTH, ET clock 09:35 .. with t+1+h <= the 15:59 bar, same ET date; both bars must exist.
- Robustness: a one-bar delay, R'_h(t) = open[t+2+h] - open[t+2].

## Features (fixed list)
- A1 `d1`   = (buy_vol - sell_vol) / (buy_vol + sell_vol), bar t.
- A2 `d5`   = sum(delta, t-4..t) / sum(volume, t-4..t).
- A3 `big5` = sum(big_buy_vol - big_sell_vol, t-4..t) / sum(volume, t-4..t)  (big = >= 10 NQ lots).
- A4 `cvd`  = cumulative delta since 09:30 / cumulative volume since 09:30.
- B1 `imb`  = (bid_sz - ask_sz) / (bid_sz + ask_sz), snapshot at the end of bar t.
- B2 `imb5` = mean of `imb` over t-4..t.
Horizons h = 1, 5, 15, 30 minutes. Tests: 6 features x 4 horizons = 24.

## Statistic
Daily Spearman IC between feature and R_h over that day's eligible bars (days with >= 100 eligible bars).
IC = mean daily IC; t = IC / (sd / sqrt(n_days)). Two-sided (either momentum or reversal counts).

## What counts as a signal (all required)
1. |t| >= 3.1 (Bonferroni over 24 tests, family-wise 5%).
2. Sign stable: Study A — same sign in each of Jun, Jul, Aug 2025. Study B — same sign in >= 70% of calendar
   years 2011-2025 and in each of 2023, 2024, 2025.

## What counts as tradable (only for signals; all required)
Rule: trade the top and bottom decile of the feature in the IC's direction, hold h minutes.
Decile cut-offs come only from earlier data: Study A — June's cut-offs applied to Jul+Aug; Study B — the prior
calendar year's cut-offs applied to the next year (2011-2025).
Round-trip MNQ cost, RTH market in/out: commission 2 x $0.85 + half-spread 2 x 0.5 tick = $2.20 = 1.10 pts.
1. Mean signed move per trade >= 1.65 pts (1.5 x cost, i.e. survives the cost stress).
2. Net per trade after 1.10 pts > 0 in every sub-period (Study A: Jul and Aug; Study B: each of 2023, 2024, 2025).
3. With the one-bar delay, mean signed move >= 1.10 pts.

## Decisions fixed now
- YES (any test clears signal + tradable): design batch-5 families on that feature, pre-registered, full
  walk-forward. For Study A this needs more trades history: ask the owner before buying (credit only).
- SIGNAL BUT NOT TRADABLE: flow is informative but too small to pay costs on its own. Buy no more trades data.
  Flow may only enter a future family as a filter, and that family's trials count as new tests.
- NOTHING SIGNIFICANT: kill the order-flow direction at 1-minute resolution.

## Descriptive only (not tested, no decision attached)
- NQ RTH quoted spread and top-of-book size by year, to check the cost model's 1-tick RTH spread assumption.

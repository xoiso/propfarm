# screen500 — protocol (frozen before any rule was run on market data)

Owner's idea (2026-09-28): put ~500 strategies through the same tests and make any that pass go through every
fail-safe. Written 2026-09-28 before any of these rules touched market data. This file's sha256 and the sha256 of
`rules.json` are recorded in `results/ledger/trials.jsonl` (500 trials, stage `screen`); the script refuses to run
if either changed. Status: EXPLORATION (screen). A survivor is not a strategy verdict: it becomes a candidate family
that must then pass the full lab (kill criteria v5) and the one-look vault like any other.

## Rules
`propfarm/strategies/screen.py`: a fixed grammar (6 entry ideas x follow/fade x 6 filters x 3 stops x 3 targets x
4 exits = 28,512 complete rules), 500 drawn without replacement with seed 20260928 -> `rules.json`. Nothing is tuned
per rule. 1 micro per market, costs from config/execution.yaml (MNQX as MNQ, ESX as MES, RTYX as M2K), all Lucid
rules enforced by the engine. Conservative cost choice: limit entries pay the half spread like market orders (a
limit that is already marketable on arrival does). The code and configs that define the rules and their costs are
hashed at freeze (screen.py, common.py, engine/fast.py, lab/execution.py, execution.yaml, instruments.yaml, this
script) and the run refuses if any changed. The whole screen runs ONCE; its verdict goes to the ledger.
Lookahead audit before the run: all 500 rules on synthetic data at random cutoffs plus every decision clock.

## Round 1 — discovery: 2010-06 .. 2017-12, NQ (MNQX) + ES (ESX)
Daily P&L of each market (days without trades = 0), summed into one pooled daily series.
Survives if: pooled daily t >= 2.0, net > 0 on NQ AND net > 0 on ES, >= 100 trades in total.

## Round 2 — confirmation on years round 1 never saw: 2018-01 .. 2025-08, NQ + ES + RTY (RTYX)
With k survivors, the bar is corrected for k: pooled daily t >= max(2.0, z(1 - 0.05/k)) (one-sided Bonferroni,
never below round 1's bar).
Confirmed only if ALL hold:
1. pooled daily t >= the corrected bar;
2. net > 0 on each of NQ, ES and RTY;
3. drift control: beats >= 95% of `time_shift` nulls (same day, same direction, entry moved 30-180 minutes later
   but still inside the same cash session; a trade with < 30 minutes of room after it is moved 30-180 minutes
   EARLIER instead - conservative) AND >= 95% of `day_shuffle` nulls (same clock time and direction, random day of
   the window) - 200 reps each (>= 150 valid required), pooled over the three markets, compared on GROSS $/trade so
   entry-cost differences cannot decide it. A rule that only harvests the market's upward drift keeps its profit
   when its entry time moves, so it cannot beat time_shift.

## What happens next (fixed now)
- Confirmed rules -> each becomes a pre-registered lab family (its single rule, no grid), run under kill criteria v5
  on MNQX, then the one-look vault. Only then could it reach paper trading.
- Nothing confirmed -> the mass-screen approach is answered for this grammar: no strong simple intraday edge.
- Honest limits: round 2 has ~7.7 years; an edge of Sharpe ~0.5 cannot reach a corrected bar of ~2.9, so this
  screen only finds STRONG edges. The 2018-2025 years were used by earlier families (other rules), so round 2 is
  untouched for these 500 rules, not for the researcher.
- Disclosure: before freezing, 3 of the 500 rules (ids 0 orb-follow, 437-type pdhl-fade, 494 tod-15:30) were run on
  ES 2018+ to smoke-test the cost and null helpers (all three lost money). Nothing in the grammar, seed, rules or bars
  was changed afterwards; they are a round-2 sample the author has seen.

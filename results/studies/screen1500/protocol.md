# screen1500 — protocol (frozen before any rule was run on market data)

Owner's request (2026-09-28): "try running 1500 more strats all different and all made by you, think outside the
box". Written 2026-09-28 before any of these rules touched market P&L. This file's sha256, the sha256 of `rules.json`
and the hashes of every file that defines what a rule means or costs (wide.py, common.py, macro.py, rebalance.py,
engine/fast.py, lab/execution.py, execution.yaml, instruments.yaml, macro_calendar.yaml, this script) are recorded in
`results/ledger/trials.jsonl` (1500 trials, stage `screen`); `scripts/screen1500.py run` refuses if any changed, and
runs ONCE. Status: EXPLORATION (screen). A survivor is not a strategy verdict: it becomes a candidate family that must
pass the full lab (kill criteria v5) and the one-look vault like any other.

## Rules (`propfarm/strategies/wide.py`)
Deliberately NOT chart patterns (screen500 and 23 families covered those). A rule = 1 or 2 boolean conditions (AND) +
long|short + a holding window; 1 micro, market orders at the window start, exit at the window end or the Lucid flat,
no stop or target; only NYSE trading days. 93 conditions in 5 families:
- calendar (known in advance): weekday, turn of month, mid-month, options-expiration week / Friday / week after,
  day before / after an NYSE holiday, FOMC / CPI / jobs days and the day before FOMC, new / full moon (+-2 days),
  Monday after a DST change, Nov-Apr vs May-Oct, Dec 15-31, January, quarter-end week, Friday the 13th;
- own market (completed sessions): last session's return sign and z (+-1, +-2), 3/5/20-day return in the top/bottom
  20% of its past year, 3+ day up/down streaks, above/below 50- and 200-day averages, within 1% of the 1-year high or
  10%+ below it, volatility rank top/bottom 20%, 5-day vs 60-day volatility expansion/compression, NR7, inside day,
  close in the top/bottom 10% of its range, volume surge/drought;
- cross-asset (Yahoo closes before the session): VIX top/bottom 20% of its year, VIX jump/drop (+-1.5z), VIX/VIX3M
  inverted (> 1) or steep (< 0.85), dollar (DXY) jump/drop and 20-day trend, 10y yield (TNX) jump/drop, TLT 5-day
  return top/bottom 20%, HYG jump/drop, HYG lagging SPY over 5 days (< -1z), 60-day stock-bond correlation sign;
- cross-index (completed sessions): Nasdaq-minus-S&P futures return, 1-day z (+-1.5) and 20-day top/bottom 20%;
- intraday state (only for windows that start after it is known): Asia (18:00-02:00), overnight (18:00-09:30) and
  Europe (02:00-09:30) moves in units of daily sigma, overnight range and volume, morning move (to 12:00), day-so-far
  move (to 15:00).
Windows: day 18:00->16:44 | overnight 18:00->09:25 | asia 18:00->02:00 | europe 02:00->09:25 | cash 09:30->15:55 |
open_hour 09:30->10:30 | midday 12:00->15:00 | last_hour 15:00->15:55.
Grammar: every valid single-condition rule (1,360) and every valid pair (18,806: different condition groups, both
conditions true on >= 10% of sessions and joint rate >= 3%); 500 singles + 1,000 pairs drawn without replacement with
seed 20260929 -> `rules.json`. Nothing is tuned per rule.

## Independent pre-freeze review (2026-09-28) - fixed before freezing
No lookahead found. Fixed: (MAJOR) own-market and Nasdaq-vs-S&P returns now use the REAL traded price (the stored
futures are difference back-adjusted: in 2010 NQ's stored close was ~3,477 points above the real price, which
compressed log returns ~0.35x and distorted drawdown / volatility-rank levels); volatility rank computed from those real
returns; (minor) ranks ignore missing values; "days before a holiday" / "days left in the month" use scheduled NYSE
holidays only (the Hurricane Sandy closures were announced the day before); a session trades only if its entry bar
exists within 5 minutes of the window start; every file that defines a trade is pinned and the project code hash must
be unchanged; data hashes (1m, daily, all external series) are recorded; a "run started" ledger record is written
before the first statistic (a crash after that cannot be re-run); the audit's synthetic market has varying volume so
the volume conditions are really audited.

## Disclosure (what was looked at before freezing)
- Condition FREQUENCIES (how often each condition is true, 2010-06..2025-08, MNQX and ESX) were measured to catch
  bugs and to drop pairs too rare to ever reach the 100-trade floor (the 10% / 3% cut above). No returns, prices-to-P&L
  or outcomes were computed for any condition or rule. The frequency table is frozen inside wide.py.
- The 2018-2025 years (round 2) were used by earlier families (different rules). They are untouched for these 1500
  rules, not for the researcher.

## Round 1 — discovery: 2010-06 .. 2017-12, NQ (MNQX) + ES (ESX)
Daily net P&L per market (days without trades = 0), pooled. Survives if: pooled daily t >= 2.0, net > 0 on NQ AND
on ES, >= 100 trades in total.

## Round 2 — confirmation on years round 1 never saw: 2018-01 .. 2025-08, NQ + ES + RTY (RTYX)
With k survivors: pooled daily t >= max(2.0, z(1 - 0.05/k)) (one-sided Bonferroni). Confirmed only if ALL hold:
1. pooled daily t >= the corrected bar; 2. net > 0 on each of NQ, ES, RTY;
3. beats >= 95% of 1,000 day_shuffle nulls (same window and direction on random NYSE sessions of the round-2 period)
   AND >= 95% of 1,000 random_direction nulls (same sessions, random long/short), both on GROSS $/trade pooled.

## Mechanics (fixed now)
Every rule is a subset of "long 1 micro in this window on every session", so the engine simulates that once per
market and window; a rule's trades are its sessions (shorts = minus the gross, same costs). Before any statistic, the
run checks this fast path against the engine trade-for-trade for 60 random rules on all three markets (printing only
match / mismatch) and stops on any mismatch. Lookahead audit of ALL 1500 rules on synthetic data (random cutoffs plus
every decision clock) must report 0 failures first.

## What happens next (fixed now)
- Confirmed rules -> each a pre-registered lab family (its single rule, no grid) under kill criteria v5 on its
  markets, then the one-look vault. Only then paper trading.
- Nothing confirmed -> this grammar holds no strong edge.
- Honest limit: round 2 has ~7.7 years; to clear a Bonferroni bar near 3 a rule needs roughly Sharpe >= 1.1 on its
  pooled daily P&L. This screen finds STRONG edges only; a modest real one (Sharpe ~0.5) would be missed.

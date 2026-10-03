# Liquidity & timing mechanisms (ICT / TJR / "reversal times") — liquidity@v1, frozen 2026-10-03 before running

## Why
The owner asked to decompose popular discretionary methods (TJR, ICT, PB Trades, Ryan Wilson clips) into mechanisms
and test each as X -> Y under Z. Mechanized versions already failed as complete systems (sweep_reclaim@v2 on 15-minute
swing sweeps, iso_levels@v1); this study asks the mechanism questions directly, with the levels those traders name.

## Data and split
NQ (MNQX) and ES (ESX) 1-minute bars, real points (back-adjusted differences are exact). DISCOVERY: NQ 2010-06 ..
2017-12. CONFIRMATION (never looked at for this question): NQ 2018-01 .. 2025-08 and ES 2010-06 .. 2025-08.
Costs in R: MNQ round trip $2.20 + 1 tick on stop exits; MES $2.95 + 1 tick (config/execution.yaml).

## Part A — liquidity sweeps during the New York morning (09:30-11:59 ET)
Levels known at 09:30 ET: PDH/PDL (previous NYSE session 09:30-16:00 high/low), ONH/ONL (18:00-09:29), Asia H/L
(20:00-23:59), London H/L (02:00-04:59). Event = the FIRST 1-minute bar of the window whose high (low) goes >= 1 tick
beyond the level. Within that bar and the next 4: a close back inside the level = RECLAIM (sweep that failed);
otherwise ACCEPTANCE (break that held). Signal bar = the first close back inside (reclaim) or the 5th bar (acceptance).
Trade at the next bar's open: reclaim -> against the sweep (short after a high is swept); acceptance -> with the
break. Stop: reclaim = sweep extreme + 1 tick; acceptance = opposite extreme since the event bar - 1 tick. Target 2R,
stop first if both touch in one bar, else exit at the 12:00 bar's open. Outcome = net R (and gross R, MFE/MAE).
PRIMARY cells: 4 level types x {reclaim, acceptance} = 8 per market (both sides pooled).
Conditions (secondary, descriptive in discovery): SMT (the other index did NOT also take its same-type level by the
signal bar), EQUAL (the swept level is within 0.05% of another level type = stacked liquidity), EARLY (event before
10:00), TREND (trade direction agrees with the previous close vs its 20-day average).

## Part B — "best reversal times" 09:30, 10:00, 14:00, 20:00, 02:00 ET (Ryan Wilson clip)
B1 descriptive: share of daily session highs/lows (18:00-16:44) printed within +-5 minutes of each named clock vs the
average +-5-minute window at the other half-hour clocks.
B2 trade: at clock C, fade the move of the previous 30 minutes (enter at C's bar open against the C-30 -> C move;
stop = that 30-minute window's extreme + 1 tick; target 2R; exit at C+90 minutes). Named clocks vs ALL other
half-hour clocks (control), net R; 09:30 uses the 09:30-09:34 move (first 5 minutes) and enters at 09:35.

## Decision (fixed now)
- Part A primary: a cell PASSES DISCOVERY if mean net R > 0 with t >= 2.50 (one-sided Bonferroni over 8 cells),
  >= 200 events. Secondary: from the 32 condition subsets (8 cells x 4 conditions, condition true), at most the 3
  with the highest t (>= 150 events, net R > 0, t >= 2.0) become candidates too.
- Part B: named clocks PASS DISCOVERY if their pooled net R beats the control clocks with difference t >= 2.0 AND
  their own net R > 0.
- CONFIRMED only if a discovery pass also has net R > 0 with t >= 2.0 on NQ 2018-2025 AND net R > 0 on ES.
  A confirmed mechanism becomes a lab family (walk-forward, nulls, money gate) and a forward paper test - not a trade.
- Nothing passes discovery or nothing confirms -> the mechanism shows no tradable edge at this level; recorded and
  closed, no re-parameterization under this version.

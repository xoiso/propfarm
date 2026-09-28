# Day-hold study — protocol (frozen before running)

Written 2026-09-27 before any of these rules was run on our data. Its sha256 is recorded in
`results/ledger/trials.jsonl` (stage `exploration`); the script refuses to run if this file changed.
Status: EXPLORATION (3 tests, logged as trials). Not a lab family: its point is the MONEY translation, not timing skill.

## Why
The Lucid money model (`propfarm/farm/economics.py`, results/studies/lucid_economics/) says an after-cost Sharpe of
~0.5 is already worth ~$300 per eval, while intraday rules keep dying on costs. A position held through the whole
Lucid day (18:00 reopen -> 16:44 flat) pays one round trip (~$3 per micro) against a daily move of ~$300 per micro,
so costs stop mattering. What such a position earns is mostly the market's drift (beta), plus any trend timing.
R1's outcome is common knowledge (the Nasdaq rose a lot in 2010-2025); the question is what it is worth inside
Lucid's rules, and how badly a bear market hurts.

## Rules (fixed; no parameters searched)
Enter at the first 1m bar at/after 18:00 ET (the Lucid reopen that starts trading day D), exit at the engine's
Lucid flat (16:44 ET, or the last bar before an early close). One MNQ micro. Direction from completed sessions only:
- R1 `long`: always long.
- R2 `ma200`: long if the last settle is above its 200-session average, else no position.
- R3 `mom120`: long if the last settle is above the settle 120 sessions earlier, else short.
Data: MNQX 1m 2010-06 .. 2025-08 (pre-vault). Costs: config/execution.yaml, plus the x1.5 stress.

## Measures
Net $/day, annualised Sharpe of daily P&L (flat days count as 0), max drawdown, by year and by half
(2010-06..2017-12, 2018-01..2025-08). Money model: bootstrap the rule's own days (pnl + intraday low) at 1, 2 and
3 micros, both payout policies; report the best EV per eval (fee $115.40 and $192), pass rate, days per attempt.
Also bootstrap 2022 alone (bear year) and 2018-2025 alone.

## Decision (fixed now)
A rule is a DRIFT-HARVEST CANDIDATE only if: full-period net Sharpe >= 0.5, AND >= 0.3 in each half, AND the
full-period bootstrap EV >= +$150 per eval at the discounted fee. A candidate goes to the owner as a decision - it is
a bet that the market keeps rising, made cheaper by Lucid's capped losses; it is not a timing edge - and gets no
vault look without his OK. No candidate: the direction is closed and no variant is tried.

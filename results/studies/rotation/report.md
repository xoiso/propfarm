# Recency rotation ("Lil Fish method") — result (2026-09-29): NO EDGE, closed

Protocol frozen before running (`protocol.md`, sha256 de065a67…, trials ledger `rotation@v1`, 8 tests).
`python scripts/study_rotation.py matrices` then `run` -> `result.json`. Rule P&L matrices were checked against the
screens' own round-1 numbers (identical to the cent) before the run. Weekly rotation 2010-12 .. 2025-08 (~770 weeks).

## Result: picking the recent winners from a strategy library LOSES money, everywhere

| library / market | last week (V5) | last month (V20) | last quarter (V60) | 6-month-profitable, then last month (V20f) |
|---|---|---|---|---|
| L1 intraday rules, NQ | -$3,903 (t -1.01) | -$1,887 (-0.50) | -$210 (-0.05) | -$924 (-0.25) |
| L1 intraday rules, ES | -$14,255 (-6.01) | -$13,010 (-5.68) | -$8,170 (-3.88) | -$9,695 (-4.50) |
| L2 condition rules, NQ | -$18,348 (-2.16) | -$7,641 (-0.91) | -$13,155 (-1.82) | -$8,591 (-1.07) |
| L2 condition rules, ES | -$16,033 (-3.24) | -$7,150 (-1.37) | -$9,960 (-2.23) | -$5,638 (-1.14) |

(net $ at one micro-equivalent, t of daily P&L). Bar: t >= 2.50 on NQ + beats 99% of random picks + both halves + ES
positive. 0 of 8 pass; 0 of 16 are even positive. **Verdict: NO EDGE.**

## What it taught us
- Rankings DO persist (rank correlation between last-L and next-week P&L is positive, t 2-13), but the persistence is
  at the BOTTOM: rules that trade a lot keep paying costs, so the losers keep losing. Recent WINNERS do not keep
  winning: a rule that had a good week or month had mostly been lucky, and the next week reverts.
- The top-5 is usually a set of busy rules (opening-range fades and follows, momentum) that happened to catch the
  last few moves; it is not a regime detector. Correlation with the market's daily return is ~0 to -0.1.
- In L2, picking the recent winners did far worse than picking at random (random picks often include rules that
  rarely trade and so pay less cost).
- "All profitable in the 6-month backtest" (V20f) does not help: with hundreds of rules, many are profitable over
  any 6 months by chance.

## About the video
Three passed evals are weak evidence: with zero edge about 25% of Lucid evals pass within 60 days, so three passes
is what ~12 attempts at random would produce, and videos show the passes, not the failures. The method he describes —
select by recent backtest performance — is testable, and on 2,000 strategies over 15 years it is worse than random.
No other k, look-back or library is tried under this protocol.

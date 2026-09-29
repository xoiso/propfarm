# Recency rotation ("Lil Fish method") — rotation@v1, frozen 2026-09-29 before running

## Claim being tested (owner's video, 2026-09-29)
A trader keeps a library of backtested strategies and each period trades the ones that did best in the last week or
few weeks, because recent winners fit the current market "season" (expansion vs consolidation). He shows three passed
prop evals as proof (three passes are weak evidence: with zero edge ~25% of Lucid evals pass within 60 days).

Mechanism if real: strategy returns are PERSISTENT over weeks (regimes last longer than the look-back), so trailing
performance predicts next week's performance. Null: no persistence beyond noise; picking recent winners = picking at
random. How we could be fooled: persistence that is only the market's own drift (long rules win in bull runs), or a
library so correlated that "top 5" is one bet.

## Libraries (fixed, already exist; nothing new is generated)
- L1 = results/studies/screen500/rules.json: 500 intraday rules (opening range, momentum, gap, VWAP, prior-day levels,
  time of day x follow/fade x filters x stops x targets x exits) - both expansion and consolidation types.
- L2 = results/studies/screen1500/rules.json: 1,500 session-window rules conditioned on calendar / own-market /
  cross-asset states (long or short).
Daily net P&L per rule at 1 micro, costs config/execution.yaml, all Lucid rules (16:44 flat) - the same code paths the
screens used (L1: screen.signals + engine, limit entries costed as market; L2: screen1500 per-window tables).
Disclosure: both libraries were screened before (round 1 on 2010-2017 NQ + ES; L2 round 2 on 2018-2025); nothing from
those results is used to choose anything here, and this question (persistence of rule performance) was never asked.
Markets: NQ (MNQX) primary, ES (ESX) replicate. Period: each library's first computable session .. 2025-08 (vault excluded).

## Rotation rule
At the first session of each ISO week, score every rule by its net P&L over the previous L sessions (strictly before
that session). Trade the top k = 5 (ties -> lower rule id) for the whole week. Portfolio daily P&L = mean of the five
rules' daily net P&L (one micro-equivalent). Variants (4 per library, 8 tests):
- V5: L = 5 (last week) - V20: L = 20 (last month) - V60: L = 60 (last quarter)
- V20f: only rules with net > 0 over the previous 126 sessions ("all profitable in the 6-month backtest"), then top 5
  by L = 20; fewer than 5 qualify -> trade those; none -> flat that week.

## Measures
Daily t of the portfolio's net; total net; halves (start..2017-12, 2018-01..2025-08); persistence IC = each week's
Spearman correlation across all rules between the L-session score and the next week's net P&L (mean, t over weeks);
null = 1,000 random 5-rule picks per week from the same universe (V20f: the filtered universe), percentile of the
variant's total net; mirror = bottom-5 portfolio. Descriptive: always-long day hold over the same days; which rule
types get picked.

## Decision (fixed now)
EDGE only if, on NQ: daily t >= 2.50 (one-sided Bonferroni 0.05 / 8), beats >= 99% of random picks, net > 0 in both
halves, AND the same library + variant has positive net on ES. Otherwise: recency rotation shows no edge on our
libraries (the video's method is indistinguishable from picking at random / riding the drift).
EDGE -> Lucid money model and a separately pre-registered one-look vault test on NQ 2025-09..2026-08. NO EDGE -> closed;
no other k, L or libraries are tried under this protocol.

# Gamma audit — was the dealer-gamma mechanism tested correctly? (frozen 2026-09-29 before running)

Background: gamma_momentum@v1 (a trading rule: previous close -> 15:30 move, traded 15:30 -> 16:00 after
negative-GEX days, with costs, walk-forward selection) was positive on ES/NQ but far from significant. The owner asks
whether that was a HYPOTHESIS failure or an EXPERIMENT failure. Two small checks separate the questions. Data
(existing, free): ESX / MNQX 1m (real prices = close - adj), SqueezeMetrics GEX (value dated D published ~05:30 ET
D+1, so it is known before session D+1's cash open), Yahoo VIX. Period 2011-05..2025-08 (vault excluded).

## G1 — does the paper's mechanism exist at all in our data? (statistics, no costs, no selection)
Per NYSE session S (full cash session, no early close): r_ROD = price at 15:30 (last bar before) / previous NYSE
session's 16:00 price - 1; r_LH = price at 16:00 / price at 15:30 - 1 (real prices). NEG = latest published GEX < 0.
Regressions (HC1 robust t): r_LH on r_ROD separately on NEG and on non-NEG sessions, per market; plus the pooled
interaction r_LH = a + b r_ROD + c NEG + d r_ROD x NEG.
Prediction if the mechanism is real (Baltussen et al. 2021): slope on NEG sessions > 0 (t >= 1.65) and larger than
on non-NEG sessions (d > 0). FALSIFIED if the NEG slope is <= 0 or t < 1.65 on BOTH ES and NQ.
Economics reported beside it: mean gross points of sign(r_ROD) x (16:00 - 15:30 price move) on NEG sessions vs the
modelled round-trip cost.

## G2 — does vendor GEX carry information beyond simpler variables? (volatility, out of sample)
Target: log realized variance of session S's cash hours (sum of squared 5-minute log returns 09:30-16:00, real
prices). Base model (known before S's open): HAR (log RV of the last session, mean of last 5, mean of last 22) + log
VIX (last close before S). Full model: base + NEG + GEX rank in its previous year. Expanding-window OLS, first fit on
2011-05..2013-12, re-fit monthly, forecasts 2014-01..2025-08. Clark-West test of equal accuracy (nested models).
GEX ADDS INFORMATION if Clark-West t >= 1.645 on ES or NQ (report both, and the out-of-sample R-squared gain).
FALSIFIED (vendor GEX adds nothing beyond VIX + recent volatility) if t < 1.645 on both.

## What each outcome means (fixed now)
- G1 falsified and G2 falsified: kill the gamma line; the vendor measure only restates the volatility regime.
- G1 holds but the gross move is below costs: the mechanism is real but not tradeable at our costs -> stop.
- G2 holds: GEX contains risk information -> the only allowed follow-up is a separately pre-registered test of GEX
  as a RISK / no-trade input for the Lucid path (does it raise EV per eval), not a new directional rule.
- Independent reconstruction of gamma from raw option chains is worth money ONLY if G2 holds (the vendor measure
  shows real information worth sharpening).

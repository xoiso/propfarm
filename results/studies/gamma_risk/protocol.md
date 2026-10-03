# Gamma risk follow-up (gamma_risk@v1) — frozen 2026-09-29 before running

Why this exists: the gamma audit (results/studies/gamma_audit/) found G2 HOLDS — SqueezeMetrics GEX improves
out-of-sample forecasts of the session's realized volatility beyond HAR + VIX (Clark-West t 7.3 ES, 5.9 NQ; OOS
R-squared gain 2.1% / 1.3%). Its fixed outcome rule allows ONE follow-up: a pre-registered test of GEX as a RISK /
no-trade input for the Lucid path, not a new directional rule. Before spending anything on raw option data we must
also know whether GEX's information is just a restatement of simpler FREE variables. Three tests, logged as trials.

Data (existing, free, pre-vault only): ESX / MNQX 1m (real prices = close - adj), SqueezeMetrics GEX, Yahoo VIX and
VIX3M. Same session set, realized-variance target and expanding monthly OLS as the gamma audit (scripts/gamma_audit.py
functions are reused unchanged).

## G2b — is GEX's volatility information replicable from simpler free variables?
Base2 (known before session S's cash open) = HAR (log RV last session, mean of last 5, mean of last 22) + log VIX
+ r1 (last completed session's close-to-close real log return) + r5 (last 5 sessions' real log return)
+ dd (log of last close / highest close of the last 252 sessions) + log(VIX / VIX3M) (last closes before S).
Full2 = Base2 + NEG + GEX rank (as in G2). Forecasts 2014-01..2025-08, Clark-West (Newey-West 5 lags; plain t also
reported). GEX UNIQUE if CW t >= 1.645 on ES or NQ. FALSIFIED (GEX's information is available from free price/VIX
data) if t < 1.645 on both. Also reported: OOS R-squared gain of Base2 over the G2 base (what the free variables add).

## G3 — does forecast risk tell the Lucid path when NOT to trade?
Carrier: the only positive-EV Lucid use we have (not an edge — a drift bet): long 1 MNQ micro for the whole Lucid day,
entry at the 18:00 ET reopen that starts day D, flat 16:44 ET; costs config/execution.yaml. MNQX.
Forecast of day D's cash-session log RV made at 18:00 before D with only what is known then: HAR through D-1's cash
session, VIX close of D-1, GEX dated D-2 or earlier (GEX dated D-1 is only published ~05:30 ET on D, after entry).
Expanding OLS re-fit at each month start (first fit on sessions 2011-05 .. 2012-06, forecasts from 2012-07), so every
forecast is out of sample. Rank of each forecast among the previous 252 forecasts.
- R0: always long (baseline).
- R1: stand aside on D when the BASE forecast (HAR + VIX) ranks >= 0.8 (top fifth of the last year); else long.
- R2: same with the FULL forecast (HAR + VIX + NEG + GEX rank).
Evaluation period 2014-01 .. 2025-08. Daily P&L is re-scaled to today's contract size (x last pre-vault price /
that day's entry price) so the money model sees current dollar risk. Money: Lucid funnel (config/firms.yaml), sizes
1-3 micros x both payout policies, best EV per eval at the LIST fee ($192). PRIMARY sampler: stationary block
bootstrap of whole days, mean block 20 days (keeps volatility clustering, which is the whole point); the i.i.d.
bootstrap is reported beside it. 20,000 attempts, common random numbers across rules. Also: percent Sharpe, max
drawdown, by half (2014-2019, 2020-2025), 2022 alone, and which days/years the filter removed.

Decision (fixed now):
- RISK FILTER WORKS if R1's block-bootstrap EV/eval exceeds R0's by >= $50 over 2014-2025 AND R1 >= R0 in each half.
- GEX ADDS MONEY if R2 exceeds R1 by >= $25 over 2014-2025 AND R2 >= R1 in each half.
- Neither changes what the carrier is: a bet on the Nasdaq's drift. A working filter makes it a better-managed bet,
  labelled PROMISING (not validated); the vault year 2025-09..2026-08 is already known to be a strong up year for
  NQ, so it cannot validate a long-only overlay — only a forward paper log can.
- Raw gamma reconstruction from option chains (paid data) is justified ONLY if G2b holds AND GEX ADDS MONEY.
- If RISK FILTER fails: forecastable volatility does not translate into Lucid money for this carrier -> stop; no
  other thresholds or carriers are tried under this protocol.

Competing explanations checked descriptively (not decision inputs): the filter could just be a regime timer that
happened to dodge 2020/2022 (look at removed days by year); it could duplicate the 200-day trend filter (overlap with
price below its 200-day average); the iid bootstrap could flatter the baseline (compare with block).

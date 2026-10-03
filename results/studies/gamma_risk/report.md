# Gamma risk follow-up — result (2026-09-29): gamma line CLOSED, $0 on option data

Protocol frozen before running (`protocol.md`, sha256 e99bf636…, trials ledger `gamma_risk@v1`, 3 tests).
Script: `python scripts/gamma_risk.py` -> `result.json`; verdict in the ledger.

## G2b — is GEX's volatility information available from free variables? NO NEED FOR GEX (falsified)
Adding free, pre-open variables (last session's return, last 5 sessions' return, drawdown from the 1-year high,
VIX / VIX3M) to HAR + VIX improves the volatility forecast by 5.7% (ES) / 4.2% (NQ) of out-of-sample R-squared
(Clark-West t 9.7 / 8.7) — about three times what GEX added. With them in the model, GEX adds nothing:

| | ES | NQ |
|---|---|---|
| R-squared gain from GEX on top of the free variables | -0.3% | -0.4% |
| Clark-West t | 1.27 | -0.13 |

GEX's information about risk is a restatement of the market's own recent path and the VIX curve (negative gamma
happens after selloffs, when VIX is inverted). By the rule fixed in advance, **reconstructing gamma from raw option
chains is not justified** — it would sharpen a variable that carries nothing unique here. Spend on option data: $0.

## G3 — does forecast risk tell the Lucid drift bet when NOT to trade? NO (fails the frozen bar)
Carrier: long 1 MNQ for the whole Lucid day (18:00 -> 16:44), 2014-01..2025-08 (3,004 days), P&L re-scaled to
today's contract size (NQ 23,455). Skip days whose pre-open volatility forecast is in the top fifth of the last year.
Money = Lucid funnel, block bootstrap (mean block 20 days), list fee $192. Figures as run; the cost-scaling
correction below raises R0 most and changes no decision.

| rule | days traded | Sharpe | EV/eval, block | iid | 2014-19 | 2020-25 | 2022 alone | days per attempt |
|---|---|---|---|---|---|---|---|---|
| R0 always long | 3,003 | 0.66 | +$193 (pass 33%) | +$141 | +$133 | +$247 | -$169 | 33 |
| R1 skip high forecast (HAR+VIX) | 2,344 | 0.71 | +$333 (36%) | +$296 | +$664 | +$174 | -$181 | 53 |
| R2 skip high forecast (with GEX) | 2,347 | 0.68 | +$332 (37%) | +$302 | +$674 | +$176 | -$179 | 54 |

Frozen bar: R1 must beat R0 by >= $50 overall AND in each half. Overall +$140, 2014-19 +$531, but 2020-25 **-$73**
-> **RISK FILTER FAILS**. GEX adds nothing over the simpler forecast (R2 - R1 = -$2) -> **GEX ADDS NO MONEY**.

What it taught us (descriptive, not decision inputs):
- Risk IS forecastable before the open: the skipped fifth of days had twice the volatility (sd $963 vs $490 per day)
  and held 57% of the 100 worst days.
- But the skipped days also earned MORE on average (+$30.7 vs +$24.7 per day): high-risk days pay a risk premium.
  Standing aside removes drift along with danger. In 2014-19 the trade-off favoured skipping; since 2020 (V-shaped
  rebounds) it did not. That is regime dependence, not a stable edge.
- Per unit of time the filter barely helps: +$333 over 53 days vs +$193 over 33 days is ~$6.3 vs ~$5.9 per attempt-day.
- It does not rescue bear years (2022: -$181 vs -$169). The filter overlaps with "below the 200-day average" on only
  41% of skipped days — a different signal, but no better outcome.

## Correction after independent review (same day; ledger corrections.jsonl)
The re-scaling multiplied NET P&L, so the fixed ~$2.69/day cost was inflated in early years (by up to $13.8/day in
2014), which understated the always-long baseline most. Re-run with only the gross move re-scaled (seeds 11/12/13):
R0 +$270-288/eval; R1 still loses to R0 in 2020-25 on every seed (R1 $170-190 vs R0 $245-274) -> RISK FILTER still
FAILS; R2 - R1 overall +$26..+52 but R2 < R1 in 2014-19 on every seed -> GEX ADDS MONEY still FAILS. No decision
changes. Also noted: G3 can only use the GEX print from two days earlier (18:00 entry); with it GEX adds nothing even to
the volatility forecast - its extra information fades within a day. Monte Carlo seed noise is $15-30 per EV.

## Status
Dealer gamma (vendor GEX): directional effect INCONCLUSIVE (weak, infrequent, already failed as a rule); risk
information REDUNDANT with free variables; risk filter for the Lucid drift bet REJECTED by its frozen bar. The gamma
line is closed. No other thresholds or carriers are tried under this protocol.

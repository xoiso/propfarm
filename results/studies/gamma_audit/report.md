# Gamma audit — result (2026-09-29)

Protocol frozen before running (`protocol.md`, sha256 95936704…, trials ledger `gamma_audit@v1`). Script:
`python scripts/gamma_audit.py` -> `result.json`. ES and NQ, 3,568 full NYSE sessions 2011-05-02 .. 2025-08-29
(vault excluded). GEX < 0 on 335 sessions (9.4%).

## Why this audit
gamma_momentum@v1 was a TRADING RULE (walk-forward selection over 8 variants, costs, Lucid flat). Its failure could
mean the mechanism is absent, or that the rule/selection/costs hid it. G1 asks the mechanism question directly
(no costs, no selection); G2 asks whether the vendor's gamma number carries information at all, in the place the
theory says it should matter most (volatility), beyond simple variables.

## G1 — the mechanism (last half hour continues the day's move when dealers are short gamma)

| | ES slope (HC1 t) | NQ slope (HC1 t) |
|---|---|---|
| negative-GEX sessions (n 335) | +0.067 (1.63) | +0.067 (1.92) |
| other sessions (n 3,232) | -0.000 (-0.05) | -0.000 (-0.07) |
| interaction (difference) | +0.067 (1.61) | +0.067 (1.90) |
| by period, negative-GEX only | 2011-15 +0.083 (1.38), 2016-20 +0.082 (1.17), 2021-25 +0.030 (1.42) | +0.075 (1.53), +0.090 (1.29), +0.033 (1.68) |

Frozen rule: falsified only if the negative-GEX slope is <= 0 or t < 1.65 on BOTH markets. NQ t 1.92 -> **G1 HOLDS
(weakly)**. The pattern is the paper's: the effect lives only on short-gamma days, is zero otherwise, and has the same
sign in every sub-period; but it is small and, in 2021-2025, about a third of its earlier size.
Economics (trade the day's direction 15:30 -> 16:00 on every negative-GEX session, no threshold): ES +2.26 points gross
vs 0.59 round-trip (+$8.33 per MES trade), NQ +5.90 vs 1.10 (+$9.60 per MNQ trade); gross t 2.17 / 1.69.
About 23 such sessions a year, bunched in selloffs (41% of 2022's sessions).

## G2 — does vendor GEX tell us anything simple variables don't? (volatility, out of sample 2014-01..2025-08)
Target: log realized variance of the cash session (5-minute returns). Base: HAR (last session, 5-day, 22-day) + log VIX.
Full: + negative-GEX flag + GEX rank. 2,903 out-of-sample sessions.

| | ES | NQ |
|---|---|---|
| out-of-sample R-squared of the base model | 0.70 | 0.67 |
| R-squared gain from adding GEX | +2.1% | +1.3% |
| Clark-West t (Newey-West 5; plain) | 7.27 (8.07) | 5.90 (6.54) |

**G2 HOLDS**: GEX improves volatility forecasts beyond HAR + VIX (negative gamma -> more volatile sessions; high GEX
rank -> calmer), in 8-9 of 12 years.

## Outcome, applying the rules fixed in advance
- Not "kill" (G1 and G2 were not both falsified).
- The directional effect is real-looking but weak (t 1.6-1.9 over 14 years), infrequent (~23 sessions/yr), and was
  already tested as a tradeable rule (gamma_momentum@v1: FAIL / INCONCLUSIVE). The protocol allows no new directional
  rule. It stays INCONCLUSIVE (underpowered), not revived.
- G2 holds -> the one allowed follow-up is a pre-registered test of GEX as a RISK / no-trade input for the Lucid path,
  and a check that its information isn't simply available from free variables. That is `gamma_risk@v1`
  (results/studies/gamma_risk/).

## Was the original test adequate? (the owner's question)
Mostly yes, with two gaps this audit closed: (1) gamma_momentum only asked "gamma -> direction"; the mechanism's
stronger footprint is on volatility (G2), which was never tested; (2) the rule's selection and costs could have hidden
a real mechanism; G1 shows the mechanism is present but small. Remaining limits: GEX is one vendor's model (S&P
options only, dealer positioning assumed, method designed after much of the history); we did not reconstruct gamma
from raw option chains. Whether that is worth paying for is decided by gamma_risk G2b.

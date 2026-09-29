# Blind historical test: Claude as a discretionary trader — result (2026-09-29): NO EVIDENCE of skill

Protocol frozen before any call (`protocol.md`, sha256 3785aefa…, trials ledger `claude_blind@v1`). 400 blinded
episodes (200 NQ, 200 ES, 2011-2025, no dates / levels / instrument name), 20 fresh Claude agents x 20 episodes,
judgment only (no code, no tools beyond reading the batch and writing the answer). Graded with the research engine
(18:00 -> 16:44, MNQ / MES costs) by `scripts/claude_blind.py grade` -> `result.json`, `calls_graded.csv`.

## Result
| measure | value |
|---|---|
| calls | 400 (long 387, flat 10, short 3) |
| skill vs always-long | -0.29 bp per call, t -0.27 (bar: t >= 2.0) |
| beats random re-assignment of the same calls | 45% (bar: 97.5%) |
| NQ / ES skill | +1.2 bp (t 0.67) / -1.7 bp (t -1.29) |
| halves 2011-17 / 2018-25 | t -0.22 / -0.19 |
| call P&L vs always-long | +0.74 vs +1.03 bp per session |
| the 13 deviations from long | 5 right, 8 wrong; net about zero |
| "recognized" flags | 14 (3.5%); without them t -0.50 |

**Verdict: NO EVIDENCE of discretionary skill.** Reading the chart blind, Claude is long 97% of the time — it is the
drift bet with a little noise — and its rare deviations do no better than chance.

## What it taught us (descriptive, post-hoc; not decision inputs)
- Confidence points the WRONG way. Long days called at confidence 3 ("calm uptrend, closed at highs, low VIX") earned
  -14 bp next session; confidence 1 ("sharp selloff, VIX spike, oversold") earned +14 bp (difference t -1.61, not
  significant). Same pattern as gamma_risk G3: frightening days pay MORE drift. Do not size up on Claude's
  high-confidence calls.
- Integrity note found by one agent: episodes of the same market on nearby days in the SAME batch can show a later
  episode containing an earlier one's outcome day (random sampling made 60 such "exposed" episodes). Only 3 of
  the 13 deviations were exposed; excluding all 60 leaves skill t +0.08. The conclusion does not change; future
  blind batches will keep each market's episodes >= 90 days apart within a batch.
- 400 calls could only have shown a large edge. The clean test of a small one is forward: claude_calls@v1, which
  started 2026-09-29 (first call before the 18:00 reopen).

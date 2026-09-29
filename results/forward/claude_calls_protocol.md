# Forward paper test: Claude as the trader (claude_calls@v1) — frozen 2026-09-29 before the first call

Question: does Claude, reading the day's public news and market state, make Nasdaq calls with real skill — skill
beyond simply being long (the drift that paid in 2010-2026)? A backtest of Claude is impossible (it has read the
history), so this is forward only: every call is written before its outcome exists.

## The call
- One call per Lucid session S (Mon-Fri; NYSE holidays skipped). Written by a scheduled Claude session on the evening
  before S (Sun-Thu, ~17:05 ET) into `results/forward/claude_calls/<S>.json` on the owner's PC:
  `{"session": "YYYY-MM-DD", "direction": "long" | "short" | "flat", "confidence": 1-5, "reason": "...",
    "inputs": [...], "made_utc": "..."}`.
- A call counts only if the file was written (PC file time AND `made_utc`) before 18:00 ET on the evening before S
  (the Lucid reopen). One file per session; later rewrites don't count (the grader records the first version it sees
  with its file time and never changes that record).
- Paper position: 1 MNQ micro, market order at the first 1-minute bar at/after 18:00 ET (volume > 0, within 5 min),
  exit at 16:44 ET on S (or the last bar before an early close), explicit quarterly contract (8 days before expiry
  roll), research engine + cost model (config/execution.yaml). flat = no trade, P&L 0. Free Yahoo 1-minute data on the
  owner's PC (scripts/forward_claude.py, run every weekday evening). No orders, no accounts, no money.

## Grading (fixed now)
- Baseline B = always long the same session (same fills and costs). Skill per call = call net - B net.
- Early stop: after >= 30 graded calls, skill t <= -1 -> NO SKILL (stopped).
- Decision at 60 graded calls: PROMISING if mean skill > 0 AND skill t >= 1.65; otherwise NO EVIDENCE OF SKILL.
- PROMISING continues to 120 calls: FORWARD-CONFIRMED only if skill t >= 2.0 at 120 (then it goes to the owner as a
  candidate; the Lucid money model is run on the graded calls).
- Reported beside it (not decision inputs): call net P&L, hit rate of long/short calls, P&L by confidence level,
  share of long / short / flat calls, late or missing calls.
- Missing or late calls are excluded, never filled in. The verdict latches once reached.

How we could be fooled: ~60 calls can only show a very large edge (an edge worth an annual Sharpe of ~3); a
modest real skill would look like noise, and a lucky streak can look like skill — hence the fixed bar and the
120-call confirmation.

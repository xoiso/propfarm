# Blind historical test: Claude as a discretionary trader (claude_blind@v1) — frozen 2026-09-29 before any call

## Question
The owner asked: instead of a coded strategy, can Claude itself — reading the market like a discretionary trader, no
code, no indicators computed for it — make calls with an edge? The forward test (claude_calls@v1) is the clean test
but takes months. This is a fast historical screen. Its weakness is memory: Claude has read about 2010-2025, so the
data is BLINDED (no dates, no price levels, no instrument name) to make recognition hard, and every call carries a
"recognized" flag.

## Episodes (fixed by seed before any call)
400 Lucid sessions S drawn at random (seed 20260930) from NQ (MNQX) and ES (ESX), 200 each, S in 2011-01 .. 2025-08
(pre-vault), each with >= 60 prior sessions. Shuffled across years; 20 batches of 20.
What the trader sees (all known before the 18:00 ET reopen that starts S), prices as % of the last close (= 100.00),
real prices (close - adj):
- the last 60 daily bars (open, high, low, close; volume / its 60-day average);
- the last session's overnight part (18:00 -> 09:30) as one bar, its cash session in 30-minute bars 09:30-16:00, and
  16:00-17:00 as one bar;
- VIX: rank of the last close vs its previous year (0..1), 1-day and 5-day % change;
- the weekday of S. Nothing else (no dates, levels, news, or market name: "a US equity index future").

## The trader
One Claude agent per batch (same model, fresh context), told to act as a discretionary trader: read each episode
and decide long / short / flat for ONE micro from the 18:00 ET reopen to 16:44 ET on S; confidence 1-5; a short
reason; "recognized": true if it believes it recognizes the actual period. It must not write or run code or compute
statistics with tools — judgment only. It never sees any outcome.

## Grading (fixed now)
Outcome per episode = net return (fraction of the entry price) of 1 micro held 18:00 -> 16:44 in the call's
direction, research engine fills and costs (MNQ / MES), flat = 0. Skill = call return - always-long return.
- SKILL if: mean skill > 0 with t >= 2.0 over all graded episodes, beats >= 97.5% of 10,000 random re-assignments
  of the same calls to episodes, mean skill > 0 on both NQ and ES, and t >= 1.65 still holds after dropping episodes
  flagged "recognized".
- Otherwise: NO EVIDENCE of discretionary skill on blinded history.
- Reported beside it: call P&L, hit rate, long/short/flat mix, skill by confidence, recognized share.
SKILL -> the only clean confirmation is data after Claude's training cutoff: MNQ 2026-07-01..2026-08-31 (vault,
one look, pre-registered separately) and the running forward test. NO EVIDENCE -> recorded; the forward test
continues unchanged. Power note: 400 calls can only show a large edge (~0.1% per day in skill).

# How to play the Lucid game — result (2026-10-03)

Protocol written 2026-09-29, logged in the trials ledger 2026-10-03 before any code ran (`lucid_play@v1`, sha256
c6814714…). `python scripts/study_lucid_play.py` -> `result.json`. Real MNQX 1-minute paths 09:30 -> 16:44 ET,
3,681 sessions 2011-01 .. 2025-08, re-scaled to NQ 30,590; 20,000 attempts per policy, block bootstrap of days.
Selection on 2011-2018, validation on 2019-2025.

## Answers
**ZERO-EDGE (coin-flip direction): NO STRUCTURAL EDGE by the frozen bar** (validation EV >= +$100 at the $192 list fee).
Best play: eval bracket "take-profit = everything left to the $3,000 target, stop $1,150, 10 micros" + funded
"hold 1 micro, take payouts as soon as allowed": +$41 (selection) / +$60 (validation) per eval at the list fee,
**+$118 / +$137 with the ~$115 discount code**; the naive 1-micro hold is -$49 / -$27. So Lucid is roughly fair to a
trader with no edge, slightly positive with a discount code if the eval is played for variance — which is how most
"winners" are made: structure and luck, not skill.

**DRIFT (always long): BETTER PLAY** — same aggressive eval bracket (stop $600) + funded 1-micro long hold, waiting for
the payout cap: +$144 (selection) / **+$291 (validation, list fee) vs +$181 for the naive hold**; +$367 with the
discount code.

| validation 2019-2025 | eval pass rate | days to pass/fail | funded payout to trader | EV per eval (list / discounted) |
|---|---|---|---|---|
| zero edge, naive (1 micro hold) | 26% | 13 | $642 | -$27 / +$50 |
| zero edge, best play | 39% | 2.4 | $642 | +$60 / +$137 |
| drift, naive | 34% | 14 | $1,091 | +$181 / +$258 |
| drift, best play | 43% | 3.7 | $1,132 | +$291 / +$367 |

## What it taught us
- The eval is a barrier problem, not a trading problem. A wide target with a tight stop and a few micros passes
  ~39-43% of the time in 2-4 days whatever the direction; a 1-micro hold passes 26-34% and takes 2-3 weeks. Faster
  attempts also mean less exposure to bad regimes.
- The funded stage is the opposite: the 40% consistency rule (largest day <= 40% of the cycle's profit) punishes big
  days, so small steady exposure (1 micro) beats every daily bracket tested.
- Without a market edge, the best play only gets close to break-even at list price. Discount codes, not trading, make
  the difference.

## Caveats (written before running, still open)
1. Fills are modelled on 1-minute bars (limit fills only when price trades a tick through; stops 1.5 ticks worse).
2. Lucid's terms have catch-all language against tactics that "do not reflect real-world trading conditions"; a
   10-micro all-or-nothing eval bracket might be treated as gambling. Verify with Lucid before using it.
3. Rules and prices change; after payout 5 the account is valued at $0 here (conservative).
4. Monte Carlo noise is about $15-30 per EV figure.

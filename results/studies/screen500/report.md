# screen500 — result (2026-09-28)

Protocol frozen before any rule touched market data: `protocol.md` (sha256 954be707…), `rules.json` (ec1667b2…),
plus pinned code/config hashes, all in the trials ledger (500 trials). Lookahead audit: 0 failures across all 500
rules x 36 cutoffs (`audit.json`). Run once: `python scripts/screen500.py run` -> `round1.csv`, `result.json`.

## Verdict: NOTHING CONFIRMED — not one of 500 rules survived round 1

Round 1 (2010-06 .. 2017-12, NQ + ES, 1 micro each, after costs):
- 0 of 500 reached pooled t >= 2 (the bar). Best: t 0.73 (10:00 momentum, trend-against filter).
- 493 of 500 lost money (98.6%); 417 lost significantly (t <= -2). Median t -4.0.
- Every entry idea lost on median: orb -6.7, pdhl -5.5, tod -4.2, mom -3.7, vwap -3.2, gap -2.5; follow -3.5,
  fade -4.5. Round 2 never ran (nothing to confirm).

Before costs (post-hoc, descriptive only: `scripts/screen500_gross.py` -> `round1_gross.csv`):
- median gross $0.16 per trade LOSS, t distribution centred at -0.2 (sd 1.25): what random rules on an efficient
  market look like. 8 rules had gross t >= 2, which is about what pure luck gives out of 500 (~11 expected).
- So there is no hidden signal that costs are eating: simple intraday rules on NQ/ES earn ~zero before costs and
  lose the ~$3 round trip after them.

## What it answers
Testing more strategies at a time does not help on this data: the problem is not too few tries, it is that simple
intraday price rules on US index futures carry no systematic edge to find. 500 tries is enough to have caught a
strong one if it existed.

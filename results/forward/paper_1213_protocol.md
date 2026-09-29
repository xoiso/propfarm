# Forward paper test — screen1500 rule 1213 (frozen 2026-09-29, before its first session)

Why: rule 1213 was the only near-miss of screen1500 (round 2 pooled t 2.26 vs the bar 2.33; NQ/ES/RTY all positive;
beat 100% / 99.9% of random-day / random-direction nulls) but it is NOT a candidate under the frozen screen rules. The
only clean evidence left is data nobody has seen. Owner chose this on 2026-09-28. Paper only: no orders, no money.

## The rule (from results/studies/screen1500/rules.json, id 1213; conds above_ma50 + vix_hi, window overnight, long)
For each NYSE session S from 2026-09-30 (its entry is 18:00 ET on 2026-09-29), per market (NQ -> MNQ, ES -> MES,
RTY -> M2K), 1 micro:
- signal if BOTH (a) the market's CASH index (^NDX / ^GSPC / ^RUT) last close before S is above the mean of its last
  50 closes, and (b) VIX's last close before S ranks in the top 20% of its previous 252 closes (>= 126 needed);
- long from the first 1-minute bar within 5 minutes of 18:00 ET on the evening before S (with volume) to the bar
  within 5 minutes of 09:25 ET on S;
- fills, spread/slippage and commission from the research engine and config/execution.yaml (same as the screen).
Prices: Yahoo's free 1-minute data of the EXPLICIT quarterly contract (e.g. NQZ26.CME): the nearest contract whose
expiry (third Friday) is more than 8 days after S (CME's equity-index roll), so entry and exit are always the same
contract. Fallback only if Yahoo has no data for that contract: the continuous front-month feed (NQ=F etc.), except
from 12 days before to 3 days after a quarterly third Friday (that feed may switch contracts inside the hold, which
would book the roll gap - always in the long's favour - as profit). The feed used is recorded with every fill.
Differences from the screen (fixed now, stated honestly): the 50-day average uses the cash index instead of our
back-adjusted futures closes (no rolls to adjust live); real contract prices instead of the back-adjusted series.

## Mechanics
`python scripts/forward_1213.py` runs every weekday after ~17:40 ET (Windows Task Scheduler). A session is decided
only once the needed close is final (after 16:30 ET on its date); every decision is appended to
paper_1213_decisions.csv with the time it was made (late = decided after the entry time - only if the PC was off);
paper fills are appended to paper_1213_outcomes.csv after 09:35 ET; nothing is ever edited (do not open-and-save the
CSVs in Excel). Yahoo keeps 1-minute data for ~7 days: a fill missing for 6+ days is recorded as no_data and does not
count. A lock file stops two runs overlapping; a failed download for one market never blocks the others.

## Decision rule (fixed now; independent review 2026-09-29 before the first session)
Trades in order (session, market). The t-statistic is computed on NIGHTS (net $ summed over the three markets per
session - the three index futures move together, so three same-night trades are not three independent tests; a
per-trade t would give ~17% false "promising" at no edge):
- early stop: after any session that brings the count to >= 30 trades, night-t <= -1.0 -> DEAD;
- final: on the first session that brings the count to >= 60 trades: PROMISING if mean net per trade > 0 AND
  night-t >= 1.65, otherwise DEAD;
- if 24 months pass with fewer than 60 trades, the same bar on what exists.
The first verdict is LATCHED to paper_1213_verdict.json; later trades are logged but never change it (no peeking).
PROMISING does not mean trading: it means the owner and Claude discuss the next step (e.g. a lab family on fresh data,
then a tiny live test). Expected pace: ~35-40 paper trades (~15-20 nights) a year across the three markets, so the
decision is ~1.5-2 years away, and with this little data a modest real edge may well end DEAD or unresolved.
The script, this file and the rule are hashed in results/ledger/trials.jsonl (family paper_1213@v1; the protocol was
amended once before any session, after the review - both records are there).

# Vault look — screen1500 rule 1213 on MNQ, 2025-09-01 .. 2026-08-31 (frozen before looking, 2026-09-29)

Why now: the owner wants unseen-data evidence faster than the 1.5-2 year paper test. The only unseen data in hand is
the vault year for NQ (MNQ 1m 2025-09..2026-08; ES/RTY vault data were never bought). Rule 1213 did not pass
screen1500 (near-miss t 2.26 vs 2.33), so this look is EXCEPTIONAL and logged as such in results/vault_log.json:
it can support or undercut the idea, never make it tradeable on its own. The rule may never use this vault again.

Rule (exactly as screened, wide.py definitions): session S is an NYSE day; MNQX's last completed daily close before S
is above its 50-session average (above_ma50) AND VIX's last close before S ranks >= 0.8 among its previous 252 closes
(vix_hi, >= 126 needed); long 1 MNQ at the first bar within 5 minutes of 18:00 ET the evening before S, exit at the
09:25 ET bar on S; research engine and MNQ costs (config/execution.yaml).

Read-out (fixed now): n trades, net $, mean $/trade, t (one market -> one trade per night).
- SUPPORTS: mean > 0 and t >= 1.3 (one-sided p ~0.10 - loose on purpose: a year of one market is a small sample);
- NEUTRAL: mean > 0 and t < 1.3;
- CONTRADICTS: mean <= 0.
Also shown (descriptive, decided now): always-long overnight on ALL vault sessions (the drift baseline), and the
share of vault sessions the rule traded. One run only; the script refuses a second.

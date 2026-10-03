# Vault look — "trend long" (day-hold rule ma200) on MNQ, 2025-09-01 .. 2026-08-31 (frozen 2026-09-29 before looking)

Why: after 25 families and 2,000 screened rules found no timing edge, the only rules with positive expectancy in
Lucid money are the drift harvests of the day-hold study; the best was ma200 (long the whole Lucid day when the last
close is above its 200-session average): 2018-2025 bootstrap EV +$309 per eval at the list fee, 40% pass, but -$192
in a 2022-like year, and it missed that study's frozen bar (dollar Sharpe 0.49 < 0.5). Before putting it to the owner
as a BET (not an edge) it gets one look at the only unseen data in hand. EXCEPTIONAL use of the vault, logged.

Rule (exactly as scripts/study_day_hold.py `ma200`): each session, long 1 MNQ at the first bar at/after 18:00 ET if
MNQX's last completed daily close is above its 200-session average, held to the 16:44 Lucid flat; research engine and
MNQ costs. Also shown (fixed now): always-long (rule `long`) on the same year.
Read-out (fixed now): days, net $, mean $/day, daily t, max drawdown; money model on the vault year's own days at
1-3 micros (EV per eval at list and discounted fee, pass rate). CONSISTENT if mean > 0 and daily t >= 1.0;
CONTRADICTS if mean <= 0. One year of one market: this can only catch a broken rule, not prove a good one.

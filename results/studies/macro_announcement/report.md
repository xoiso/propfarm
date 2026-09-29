# macro_announcement@v1 — result (2026-09-28)

Frozen before any run (spec 17c7bedae4b98ed1; research-period release calendar sha256 2e9cabb0c4b26fb1 inside the
spec). Calendar: config/macro_calendar.yaml (BLS archive release dates, federalreserve.gov scheduled FOMC meetings;
independent spot-check against primary sources found no errors; ES volume bursts at the release times, checked on
volume only). Independent pre-freeze review: no lookahead; 3 minor fixes applied before the run (calendar-free exit
for the `every` ablation, FOMC pre-exit 5 minutes before the actual statement time, shared CPI+FOMC day test).

## Verdicts (kill criteria v5, stitched walk-forward test windows)
| market | test trades | $/trade | t | day_shuffle / random_direction | money gate $/eval (official / owner) | verdict |
|---|---|---|---|---|---|---|
| ESX | 256 | +4.20 | 0.53 | 65% / 86% | +72 / +17 | FAIL |
| MNQX | 270 | +5.23 | 0.42 | 56% / 74% | +140 / +61 | FAIL |
| RTYX | 88 | -0.54 | -0.05 | 60% / 61% | +238 / +67 | FAIL |

The deciding comparison is the ablation: long on EVERY session earned about the same per trade (ES +$4.02 vs +$4.20
on announcement days; NQ +$6.24 vs +$5.23). Announcement days were not special in 2012-2025: the Savor & Wilson /
Lucca & Moench premium is not visible in our test years. What little is left is the ordinary long drift. Retired.

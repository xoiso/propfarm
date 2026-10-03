# gamma_momentum@v1 — result (2026-09-29)

Frozen before the GEX data existed here (spec f5eac0b0f284dfa0); independent pre-freeze review (no lookahead; fixes
applied pre-run); GEX = SqueezeMetrics daily history 2011-05..2026-09 (negative on ~9% of days; 41% in 2022).

| market | test trades | $/trade | t | PF | day_shuffle / random_dir | money gate $/eval | without the gamma filter | verdict |
|---|---|---|---|---|---|---|---|---|
| ESX | 258 | +5.03 | 0.89 | 1.22 | 99% / 95.5% | +74 | -$0.47/trade | FAIL (robustness, folds) |
| MNQX | 246 | +8.74 | 1.16 | 1.31 | 100% / 94% | +280 | +$1.03/trade | INCONCLUSIVE (t, DSR 0.15) |
| RTYX | 69 | -5.04 | -1.20 | 0.69 | 22% / 32% | -160 | -$2.86/trade | FAIL |

Reading: the new information does what the paper says - on ES and NQ the dealer-gamma filter turns a flat
late-day momentum rule into a positive one (ES -$0.47 -> +$5.03, NQ +$1.03 -> +$8.74 per trade) and beats random days
and directions - but negative-gamma days are rare (~250 test trades in 13 years) and the effect is too small to clear
t >= 2 or the deflated Sharpe. RTY (Russell options gamma is not S&P gamma) loses. Not a candidate (needed PASS on one
market and positive on the other two). Retired.

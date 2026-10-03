# Research memory (structured) — updated 2026-09-29

Statuses: UNTESTED, EXPLORATORY, PROMISING, ROBUSTNESS REQUIRED, OUT-OF-SAMPLE REQUIRED, FORWARD TESTING, VALIDATED,
REJECTED, INVALIDATED, INCONCLUSIVE. Evidence lives in results/ (ledger = append-only record of every trial/verdict).
Nothing is VALIDATED. Scoreboard: 25 families (38 evaluations) + 2,000 screened rules + 1 basket + 6 explorations (incl. recency rotation) +
2 mechanism studies (gamma_audit, gamma_risk) + 3 vault looks, 0 PASS.

## Hypotheses

| # | hypothesis (who pays us) | data | status | evidence (short) | confidence | next step |
|---|---|---|---|---|---|---|
| 1 | Intraday breakout / momentum after the NY open (orb, noise_area, nr_breakout, trend_day, intraday_momentum) | NQ/ES/RTY 1m | REJECTED | best t 1.2-1.5, only 2021-24 regime; vault basket 2025-26 -$1,518 | high | none |
| 2 | Intraday fades / reversion (open_fade, vwap_reversion, iv_walls, trend_dip, sweep_reclaim) | 1m | REJECTED | fades lose (t -2.9); iv_walls long side = luck (trend_dip t -1.98) | high | none |
| 3 | Owner's discretionary method, mechanized (iso_levels, sweep_reclaim) | 1m | REJECTED | 7/8 variants lose before costs | medium (discretion not captured) | none |
| 4 | Mass screens of simple rules (screen500, screen1500) | 1m + daily cross-asset | REJECTED | 0/500; 5/1500 past round 1, none confirmed; median gross ~$0 | high | none |
| 5 | Rule 1213: long overnight when above 50-day avg AND VIX top 20% | NQ/ES/RTY | FORWARD TESTING | round-2 t 2.26 (bar 2.33); vault 3 trades +$2,044 (uninformative) | low | paper log on PC runs daily; decision at 60 trades (slow) |
| 6 | Equity drift (risk premium): long NQ through the Lucid day | MNQX 1m | INCONCLUSIVE — a BET, not an edge | Sharpe 0.63-0.66 (percent), loses in 2011/2018/2022; EV/eval at today's NQ ~30,600: about +$200-250 list, +$285-315 discounted, pass ~34% (2014-2025 and 2018-2025 history, block bootstrap); 2022-like year about -$166 | medium that drift is positive long-run; zero timing skill | owner's decision; forward-only evidence |
| 7 | Drift concentrated overnight | NQ/ES/RTY | REJECTED | NQ splits evenly; ES overnight flat | high | none |
| 8 | Trend filter on the drift (ma200, mom120) | MNQX | REJECTED as an edge | ma200 Sharpe 0.49 (bar 0.5); vault 2025-26 +$6,900, t 0.67 | medium | none |
| 9 | Liquidity-provision reversal after panic days (Nagel) | daily | REJECTED | NQ t 1.39, ES/RTY fail | medium | none |
| 10 | 1-minute order-flow reversal | NQ trades 3 months | REJECTED (for trading) | real signal (t -4..-5) worth 0.2-0.6 pts vs 1.1 pts cost | high | none |
| 11 | Calendar / event premia (turn of month, month-end rebalancing, macro announcements, OPEX, holidays) | calendar + 1m | REJECTED | all FAIL; announcement days no different from any day | high | none |
| 12 | Dealer gamma -> late-day continuation (Baltussen et al.) | vendor GEX | INCONCLUSIVE (mechanism weakly present, not tradeable) | slope +0.067 on short-gamma days only (t 1.63 ES, 1.92 NQ), ~23 days/yr; rule gamma_momentum FAIL/INCONCLUSIVE | medium | none (protocol forbids a new directional rule) |
| 13 | Dealer gamma carries unique volatility information | vendor GEX | REJECTED | beats HAR+VIX (CW t 7.3/5.9) but adds nothing once free returns/drawdown/VIX-curve are included (CW t 1.27/-0.13) | high | no option-data purchase |
| 14 | Forecast risk -> stand aside (Lucid drift bet) | forecasts from free data | REJECTED | better overall but worse than always-long in 2020-25 (also after the cost-scaling correction); skipped days pay MORE drift (risk premium) | medium | none |
| 15 | Diversified trend across Lucid products | reasoning | REJECTED (not run) | forced daily round trip costs 0.1-0.75 Sharpe per market | high | none |
| 16 | NQ-vs-ES spread momentum (factor timing) | reasoning | REJECTED (not run) | pair round trip ~$14/day vs ~$465 daily spread sd -> ~0.5 Sharpe lost to the daily flat, more than such factor edges earn | medium | none |
| 17 | Futures richness vs financing = leverage demand (Hazelkorn-Moskowitz-Vasudevan 2023: rich basis -> lower returns) | futures + free ^GSPC/^NDX/^IRX + SPY/QQQ dividends | REJECTED (basis@v1, run on the PC 2026-09-29) | ES slope wrong sign (NW t +0.11, needed <= -2); NQ long/flat rule +$34/eval vs bar $50 and loses in 2011-17 | medium | none |
| 18 | CFTC positioning pressure | free COT | UNTESTED | - | prior low | free; after 17 |
| 19 | Strike-level option pinning / 0DTE hedging | paid chains | UNTESTED | - | prior low for direction | not justified under the $25 budget |
| 20 | Sub-second microstructure / cross-market lead-lag | tick data | UNTESTED | - | not usable at our execution speed | none |
| 21 | Recency rotation of a strategy library ("trade what worked last week/month"; owner's video) | 2,000 library rules, NQ/ES 2010-25 | REJECTED | 0 of 16 variants even positive (ES t -3.9..-6.0); persistence is in the losers (costs), recent winners revert | high | none |
| 22 | Claude as the trader: daily long/short/flat call on NQ from the evening's news and market state | forward only (cannot be backtested) | FORWARD TESTING (claude_calls@v1) | scheduled Sun-Thu 17:05 ET from 2026-09-29; graded vs always-long | unknown; prior low | decision at 60 graded calls (~3 months) |
| 23 | Claude as a blind chart reader (400 anonymized NQ/ES snapshots, 20 agents, judgment only) | 1m/daily 2011-25, blinded | REJECTED (no evidence) | long 97% of calls; skill -0.3 bp/call, t -0.27; beats 45% of random re-assignments; confidence anti-correlated with next-day return (t -1.6) | medium | none; forward test #22 continues |

| 24 | Lucid rule structure ("how others pass"): bracket the eval for variance, small steady exposure when funded | 1m NQ paths 2011-25 | NO STRUCTURAL EDGE with zero skill (+$60/eval list, +$137 discounted; bar +$100 list) / BETTER PLAY for the drift bet (+$291 vs +$181 naive, validation) | eval = barrier problem: 10-micro bracket to the full target with a $600-1,150 stop passes 39-43% in 2-4 days vs 26-34% in 2-3 weeks; funded consistency rule favours 1 micro | medium (1m fills; Lucid gambling clause unverified) | verify Lucid's stance on all-or-nothing eval brackets before any use |
| 25 | ICT/TJR liquidity sweeps (PDH/L, overnight, Asia, London H/L; reclaim vs acceptance; SMT, equal levels, early, trend) | NQ/ES 1m 2010-25 | REJECTED | gross ~0R in every cell and market (2R hit 25-33% = coin flip); tight stops make net -0.1R to -0.8R | high | none |
| 26 | "Best reversal times" 09:30/10:00/14:00/20:00/02:00 | NQ/ES 1m | REJECTED as a trade | session extremes do cluster at 09:30/10:00 (6.2%/4.7% vs 1.4%) but fading into those clocks loses before costs | high | none |
| 27 | Index option buyers vs sellers (variance risk premium) | VIX vs next-21-day realized ES vol 2010-25 | DESCRIPTIVE (no option prices) | implied > realized 84% of days, +3.7 vol pts on average, positive every year; worst month Feb-2020 | high that the premium exists; trading it needs option data | Track B only; defined-risk selling is equity-like risk |

## Lessons (process)
- Always set a minimum trade count before a vault look (1213 fired 3 times).
- Level features give biased daily ICs; percent features on back-adjusted series are distorted (use real prices).
- A vendor number is a hypothesis: GEX looked informative until the free variables were added.
- Volatility is predictable; returns per unit of risk are not reliably higher in calm periods for index futures, so
  "stand aside when risky" gives up drift along with danger.

## TRACK A — Lucid funded (rules re-verified 2026-09-29, docs/lucid_rules.md)
Known: no timing edge survived. The only positive-expectancy use found is the drift bet (#6): EV per eval about
+$200-250 at the $192 list fee (+$285-315 discounted) at today's NQ level (~30,600), pass ~34%, ~20-35 trading days
per attempt, IF the next years look like 2014-2025 on average; about -$166 per eval in a 2022-like year. One micro is
~30% more risk than a year ago (EV ~$30-60 lower than at last year's prices). It is correlated across accounts
(several accounts do not diversify it). Stop condition A applies to edge research.

## TRACK B — $200-500 personal account (facts checked 2026-09-29; sources in the report)
- Under $2,000 only a cash account is possible (margin minimum); the $25k day-trade rule was removed on 2026-06-04
  but that does not help below $2,000. Cash trades settle next day (T+1).
- Micro futures: day-trade margin $40-100 at some brokers, but ~$5,200 (MNQ) / ~$3,200 (MES) to hold overnight.
  A 1% Nasdaq move is ~$612 per MNQ — more than the account. Ruin is a matter of days.
- E-nano futures (launched 2026-08-24; NNQ = 1/10 of MNQ): a 1% move is ~$61, but a ~$1.88 round trip is ~3 bp of
  notional, ~7-8% a year if flattened daily — the whole equity premium; overnight margin likely above $500.
- Fractional QQQ/SPY: $0 commission, ~0.1 bp spread — costs are not the problem, capital is. Even a genuine
  Sharpe-1 strategy at 15% volatility makes ~$75 a year on $500; buy-and-hold QQQ made ~18%/yr in 2010-2025
  (~$90/yr on $500) and lost ~33% in 2022.
- Conclusion: capital-limited. A strategy can be valid and still not viable at this size. The account can serve as
  a savings-style index holding or, later, a tiny live execution test for something validated elsewhere — not as an
  income source.

## Ranked next actions (highest information per cost)
1. Let the free forward paper tests run (#5 rule 1213, #22 Claude's own calls); they need no work.
2. Owner decision on #6 (drift bet on Lucid): a known-risk bet, not an edge.
3. Free: #17 basis test (frozen; needs one free fetch on the PC), then #18. Low prior; stop if it fails.
4. No data purchases. Revisit paid data only for a concrete candidate that needs validation (e.g. the ES vault year).

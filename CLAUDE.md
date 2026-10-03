# Quant Prop Farm V2

Owner: Iso (operator). Claude = architect/builder. Goal: find strategies with real, cost-adjusted,
out-of-sample edge, simulate prop evals (primary: LucidPro 50K) before paying, then paper -> live.

## Research principle (owner, 2026-09-27)
The goal is NOT a pretty backtest. It is: find an edge, establish it is likely real, measure how much capital it can
absorb, and scale it without destroying it. If the evidence does not support an edge, say so and KILL it - never
optimise until it looks profitable.
Deployment gate, in order (no step skipped): walk-forward PASS under frozen kill criteria -> one-look vault confirm
-> CAPACITY REPORT (size ladder 1/5/10/40 MNQ then NQ; size-dependent slippage from top-of-book depth and minute
volume; net edge, drawdown and eval pass rate per size; size where edge halves / vanishes; minimum account from
Monte Carlo drawdowns; never assume profit scales linearly) -> fast replay of the live bot code on recorded data ->
untouched-market replication where possible (ES/YM/RTY) -> live SIM forward test sized by trade count (>= 50-100
trades) with kill conditions frozen in advance -> real money at minimum size.
Speed choices (owner wants the wait minimised): build the live bot core in parallel with research; prefer strategies
that trade several times a day (faster forward validation); forward-test candidates side by side.

## Non-negotiables
- MONEY RULE (owner's instruction): never run anything that can charge Iso's card or spend Databento credit
  without asking him first in chat with the exact estimate. `data fetch --source databento` asks him to type 'yes'
  in his own terminal; agents must not pipe/echo 'yes' into it or build a bypass. `data cost` (free quote) is fine.
  Never sign up for paid plans/subscriptions on his behalf.
- No backtest result without `propfarm.costs` applied. Costs per instrument live in `config/instruments.yaml`.
- Backtests read only from `data/parquet/` (no vendor calls in loops).
- Futures must be back-adjusted continuous series built by `propfarm/data/continuous.py`
  (volume roll, difference adjustment). Vendor continuous series (Yahoo NQ=F) are unadjusted: quick look only.
- Data that fails `propfarm/data/validate.py` is never stored.
- Many-variant search => selection bias. Report Deflated Sharpe and CSCV-based PBO, not trade-order shuffles.

- RESEARCH FRAMEWORK (audit 2026-09-25) - the system's job is to kill false edges:
  * All strategy research goes through `propfarm/lab` (`python main.py lab run <family>`). The old single-split
    runner is retired. Never evaluate strategies any other way.
  * Lookahead: `python main.py lab audit` must report 0 failures before any run is trusted. Every family is checked
    by poisoning and truncating the future at random cutoffs; the engine is checked the same way.
  * Vault: trading days >= config/vault.yaml `start` never reach the search (lab/data.py strips them). Opening the
    vault is one look per candidate, logged in results/vault_log.json.
  * Ledger: results/ledger/*.jsonl is append-only. Every variant, rerun, ablation and verdict is a record. Never
    edit or delete it.
  * Preregistration: results/prereg/<family>@v<n>.json freezes hypothesis, grid, ablations, kill criteria and
    walk-forward design at first run. Any change -> bump the family version (new trials). Never edit
    config/kill_criteria.yaml to rescue a strategy.
  * A failed strategy is never "fixed and retested" silently: a modification is a new family version.
  * Verdicts come only from stitched walk-forward TEST windows: PASS / FAIL / INCONCLUSIVE with reasons.
- Prop eval pass rates are not evidence of edge (small size makes any strategy "pass" sometimes).
- LUCID RULES ARE HARD CONSTRAINTS inside every simulated eval (MLL, DLL, lock, contract limit, 16:45 flat).
  Kill criteria v4 (owner decision 2026-09-27, "option B"): a breach fails THAT eval, as in real life, not the
  strategy. Kill criteria v5 (2026-09-27, owner delegated the call to Claude): the edge gates are unchanged; the
  deployment gate is MONEY - expected $ per eval bought >= +$150 at the $192 list fee (propfarm/farm/economics.py,
  bootstrapping the strategy's own traded test days at its best legal size, both profiles). The v4 pass-rate gate
  (>= 40% of 60-day evals) is still computed as information. Earlier families keep the criteria frozen in their prereg.
- MONEY: downloads are CREDIT-ONLY (owner 2026-09-27): main.py credit_lock blocks anything that could exceed the
  remaining Databento credit minus a $3 buffer, before even asking; --allow-card exists only for Iso to type.
- VAULT: `python main.py lab confirm <candidate> --one-look` (config/candidates.yaml) is the ONLY way to open it;
  one look per candidate, a family can touch it once ever, full result + fingerprints in results/vault_log.json. Rules live in
  config/firms.yaml (lucid_pro_* official + *_owner variants), explained in docs/lucid_rules.md. Official and
  owner-stated versions differ on the MLL lock point and eval consistency - both are enforced until Iso decides.
  Re-verify on Lucid's site before ANY live eval and flag Iso if numbers differ.
  Lucid auto-flattens at 4:45 PM ET (earlier on holiday early closes); no overnight holds. ENFORCED by the engine
  since kill criteria v3: exit at the 16:44 bar open, and at the last bar before any early close (exchange calendar
  from bar timestamps, passed to truncated copies via Market(early_close=...)); no entries 16:44-18:00.

## Layout
- `propfarm/data/` sources, continuous, validate, resample, sessions, store, pipeline
- `propfarm/costs.py` cost model (futures ticks+commission; crypto bps+funding)
- `propfarm/billing.py` local Databento credit ledger
- `propfarm/engine/` backtest (1m execution, conservative fills), metrics (DSR, CSCV PBO), research runner
- `propfarm/farm/simulator.py` + `config/firms.yaml` prop eval rules (LucidPro hard constraints; LucidFlex kept for reference)
- `propfarm/farm/economics.py` money model of the LucidPro funnel (eval -> funded -> payouts), `capacity.py` size costs
- `docs/lucid_rules.md` human-readable Lucid rules, sources, verification date, owner-vs-official differences
- `propfarm/strategies/` signal generators: session.py (orb, intraday_momentum, open_fade), iv_walls, sweep_reclaim
  (all RETIRED v2), flows.py (batch 3, RETIRED: overnight_drift, turn_of_month, late_day_momentum, noise_area,
  vwap_reversion), trend.py (batch 4: trend_pullback, nr_breakout, trend_dip, trend_day, RETIRED),
  iso.py (batch 5: iso_levels = Iso's own level method, RETIRED); batch 6 = orb_x / noise_area_x / nr_breakout_x
  (registry only: identical code to the originals, run on ESX / RTYX); screen.py = screen500 rule grammar
- `propfarm/lab/` registry (families + Context), audit (lookahead), execution (costs: spread/slippage/latency/
  limit fill prob, gross vs net), pipeline (walk-forward, nulls, robustness, regimes, ablations, verdict),
  ledger, prereg, provenance, data (vault-enforced loader)
- `config/` instruments, execution, research (walk-forward), kill_criteria, vault, firms
- `main.py` CLI; `tests/` pytest (synthetic data only; tests/synth.py can plant an edge)

## Phase status
- Phase 1 data + costs: DONE. Gate passed on real MNQ 1m, 2025-09-01 -> 2026-09-01 ($2.22 Databento credit).
- Phase 2 engine + eval sim: DONE (tests pass). First strategy sweep_reclaim v1: FAILED gates
  (train PF 1.11 not significant, OOS PF 0.58, PBO 0.84). See results/sweep_reclaim_report.md.
- iv_walls (expected-move band fade, realized vol): FAILED gates, but mostly for lack of sample - only ~30-60
  wall touches in 8 train months, OOS 2 trades. Wider walls (z=2) look better in train (median PF 1.47) but
  DSR 0.07 after 72 trials. 1.645-sigma wall is touched ~23% of days and closed beyond ~12%. Needs more history.
- Engine note: orders now resolve in fill-time order (limit entries supported); sweep_reclaim rerun, same verdict.
- Framework audit 2026-09-25: 12-point rebuild done (see RESEARCH FRAMEWORK). Lookahead audit found and fixed real
  leaks in 4 of 5 families (same-day daily bar dependency; stops sized from the entry bar's open). Planted-edge
  synthetic -> found; pure-noise synthetic -> never PASS. DSR now uses the null variance (old cross-sectional
  estimator rejected even a planted edge).
- MNQ history 2019-05-06..2026-08-31 downloaded ($12.11); validator fixed (news whipsaws kept, weekend-open rolls).
  Research period = 2019-05..2025-08; vault = 2025-09-01 onward.
- 2026-09-26: kill criteria v2 (LucidPro hard constraints) -> all families bumped to v2.
- 2026-09-26 first full run on 2019-05..2025-08 (7 WF folds, tests 2021-10..2025-03): 0 PASS.
  orb FAIL (t 1.23; LucidPro 50K max-loss breach 2022-09-19 at 1 micro), intraday_momentum FAIL (t 0.35),
  open_fade FAIL (-$40.85/trade), sweep_reclaim FAIL (t 0.03). iv_walls INCONCLUSIVE: 104 test trades, $11.07/trade,
  t 2.16, PF 1.57, nulls 100%, PBO 0.00, but DSR 0.79 < 0.95, robustness 0.61 < 0.7; money is all on the LONG side
  (buy lower wall; short side loses) and in trending regimes; ~30 trades/yr -> can't reach a $3,000 target at 1 micro.
- 2026-09-26 bug fixed: time_shift placebo moved entries EARLIER, leaking the future (random walk: +$12/trade).
  Now forward-only, with a regression test. The 5 runs were re-measured without re-selection
  (scripts/fix_2026_09_26_time_shift.py -> results/ledger/corrections.jsonl); no verdict changed.

## Environment note
The Claude cloud sandbox cannot reach market-data vendors; downloads run on the operator's machine,
then parquet is used anywhere.
- 2026-09-26 kill criteria v3 + engine: Lucid 16:45 flat enforced; market orders filled beyond their own stop are
  booked as an immediate stop-out (were silently dropped - optimistic); walk-forward gets a final partial test
  window (research.yaml final_test_min_days 60 -> 8 folds, tests 2021-10..2025-08). v2 families RETIRED
  (`lab run all` runs only active families).
- 2026-09-26 batch 3 (flows.py, independent code review before the run, 0 lookahead failures): 0 PASS.
  overnight_drift FAIL (-$1.76/trade), turn_of_month FAIL (t 0.30, day-shuffle 57%), late_day_momentum FAIL
  (-$3.43), vwap_reversion FAIL (-$16.22). noise_area FAIL on the Lucid max-loss breach only (2025-06-23, after 2
  passed evals): 378 trades, $13.54/trade, t 1.43, nulls 96-99%, but DSR 0.44, PBO 0.57 -> would be INCONCLUSIVE.
  Pattern across batches: intraday trend-following after the NY open is weakly positive (orb t 1.23, noise_area
  t 1.43; fading the open lost, t -2.85) but far from significant on 3.9 years of test. Ledger: 1553 trials, 12
  family evaluations, 0 PASS. Biggest constraint now is sample size (MNQ only from 2019-05).
- 2026-09-27 NQ 2010-06-06..2019-05-06 downloaded ($12.93; credit left $97.74). First validation "failed" on 4
  weekend-open rolls that were REAL weekend news gaps (continuous gap == the new contract's own gap exactly, e.g.
  Sep 2011 -1.14%, Jun 2012 Spain bailout +0.72%). Fixed the validator (roll bars judged against breaks of similar
  length: weekends vs weekends) and added an EXACT builder check (continuous.roll_residuals: the continuous move
  across each roll must equal the new contract's own move; rebuild refuses > 2 pts). Controls: unadjusted NQ/MNQ
  flagged at 33/36 and 28/29 rolls (the rest had < 2 pt spreads).
- Research series for new families: MNQX = NQ 2010-06..2019-05 spliced onto MNQ at the same-expiry join
  (NQM9 -> MNQM9), costed exactly as MNQ (alias in instruments/execution.yaml). `data rebuild --symbol NQ` then
  `data splice --name MNQX --older NQ --newer MNQ` (both free). Research 2010-06 -> 2025-08 (15 years); the vault
  (2025-09 onward) is unchanged. Fingerprints: NQ 1m 2,915,856 bars 3a20d0a40961015e; MNQX 1m 5,497,942 bars
  29949194b0e702a5. Note: 2010-2014 CME schedule differed (Friday close 16:15 ET etc.); early_close_bars handles it.
- 2026-09-27 engine rules (independent review of batch 4, both engines, tests/test_engine_rules.py): orders never fill
  outside their own CME trading day; market AND limit fills beyond their own stop are an immediate stop-out (costs
  paid); on a limit's fill bar the target counts only if the bar closes beyond it; `oco` group column = one trade per
  group. Family.deps freezes the strategy module source into spec_hash (batch 4 on). lab audit: 260 synthetic days,
  every ablation, every grid value of active families.
- 2026-09-27 batch 4 (with-trend, MNQX 2010-2025, 26 folds, tests 2012-11..2025-08): 0 PASS. trend_pullback FAIL
  (-$13.45), trend_dip FAIL (-$11.38, t -1.98: buying dips in trend lost in almost every year -> iv_walls' long side
  was luck), trend_day FAIL (-$0.19 over 1,116 trades). nr_breakout FAIL on the Lucid breach only (2025-05-12):
  $11.48/trade, t 1.44, nulls 97-100%, compression filter matters (without it $3.29), but DSR 0.38, PBO 0.53 and
  the profit is 2021-2024 only (2012-2020 flat/negative). Across batches: NQ intraday breakout/momentum edges show up
  only in the 2021-2024 high-volatility regime. Ledger: 1705 trials, 16 family evaluations, 0 PASS.
- 2026-09-27 eval math (Monte Carlo, LucidPro 50K rules, best size): pass within 60 days - no edge 25%, annual
  Sharpe 1 36%, Sharpe 2 51%, Sharpe 3 65%, Sharpe 4 80%. Any-breach over a 13-year stitched test rejects even a
  Sharpe-2 strategy 1-96% of the time depending only on its daily volatility at 1 micro. Eval fee ~$140 one-time
  (third-party listing, verify). Owner decision pending on how the prop rule should gate verdicts.
- 2026-09-27 order-flow tooling: Databento `trades` schema quotes (`data cost --schema`), month-by-month download
  (`data fetch --schema trades`, raw months saved first, never re-bought), 1m flow bars (`data flow`: buy/sell
  aggressor volume, big lots, delta; front contract). Waiting for the owner's free quotes to choose what to buy.
- 2026-09-27 VAULT OPENED (first look) for breakout_basket_2026_09 (orb v2 + noise_area v1 + nr_breakout v1, each
  with its next walk-forward pick): NOT CONFIRMED. Only orb traded (the other two failed their last validation
  window): -$1,518, -$6.07/trade, daily t -0.28 over 2025-09..2026-08. The "breakouts work since 2021" pattern
  did not continue. These 3 families can never use the vault again. Batch 4 retired (evaluated under v3).
  Scoreboard: 14 families + 1 basket, 0 PASS. OHLCV-only NQ day-trading ideas at this level look exhausted;
  next real shot is order flow.
- 2026-09-27 ORDER-FLOW PILOT (exploration, protocol frozen + hashed before looking, 24 tests logged as trials):
  SIGNAL, NOT TRADABLE -> order flow at 1-minute resolution is CLOSED (buy no more trades data; flow may only be a
  filter inside a future family, as new trials). One minute of one-sided aggression is followed by a small real
  reversal (IC -0.03, t -4..-5, same on mid prices so not bid/ask bounce) worth 0.2-0.6 pts vs 1.10 pts round-trip
  cost. Big lots add nothing. Top-of-book imbalance (2010-2025): nothing tradable. Method flaw found and logged: the
  daily IC is biased for LEVEL features (cumulative delta: a random walk gives the same negative IC); `daily_ic`
  warns, a test pins it. Files: results/studies/orderflow_pilot/.
- 2026-09-27 COST MODEL IS OPTIMISTIC: NQ RTH quoted spread was 1 tick in 2010-2019 but median 2 ticks since 2020
  (1-tick share 4% in 2025). execution.yaml assumes 1 tick. No past verdict changes (all failed; higher costs only
  hurt). Need MNQ bbo-1m (we only have NQ's book) before the next family run, then update execution.yaml as a
  documented cost change (more conservative, never to rescue a strategy).
- 2026-09-27 capacity model v1 (propfarm/farm/capacity.py, scripts/capacity_ladder.py): spread + max(book walk,
  square-root impact beyond the best level), per 30-min RTH bucket, Jun-Aug 2025. Round-trip slippage per contract:
  MNQ 1-10 = 0.53 pts ($2.77 all-in), MNQ 40 = 1.29 pts ($4.28), NQ 1 = 0.53, NQ 5 = 1.46, NQ 10 = 2.04, NQ 25 =
  3.41, NQ 50 = 6.53 pts. Best-level NQ size is only ~2 contracts. Inside Lucid's 40-micro cap, capacity is not the
  binding constraint - edge is. `capacity.limits` (size where the edge halves / vanishes) and `min_account`
  (bootstrap drawdown) are ready for the first candidate.
- 2026-09-27 batch 5 iso_levels@v1 = Iso's OWN rule answers (2026-09-11..19) formalized: ATR-zigzag swings, level
  respected = untouched 20 bars, first return + bar closing off the level -> stop entry at the bar's break, stop
  beyond the level, target = next untaken swing, min R:R 1/2, 1h trend (4h when shaky) or no bias. Independent
  review before the run (no lookahead; 2 fixes applied pre-run), audit 0 failures. FAIL: stitched test 110 trades,
  -$6.88/trade, t -0.69, win rate 29%, random direction beats it 82% of the time. Over all 15 research years 7 of 8
  variants lose money BEFORE costs (gross -$2 to -$7/trade); the best is +$0.25/trade net over 290 trades. Ablation
  gains (no htf bias +$8.12 on 42 trades; no R:R floor +$5.53 on 183) are small-sample noise - not chased. With
  sweep_reclaim (FAIL), two mechanical readings of his method show no edge; any edge would have to be in the
  discretion the rules can't capture. Scoreboard: 17 families + 1 basket + 1 exploration, 0 PASS.
- 2026-09-27 LUCID MONEY MODEL (propfarm/farm/economics.py; LucidPro funded rules + fees verified today, firms.yaml
  lucid_pro_50k_funded): EV per eval at the $115 fee (list $192 ~ -$77): after-cost Sharpe -0.5 -> -$17..-$99,
  0 -> ~+$58, 0.5 -> +$357, 1.0 -> +$1,038, 2.0 -> +$4,262 (one attempt at Sharpe 1 ~ 7 months). Lucid is ~fair vs
  zero edge; any real after-cost edge makes it EV-positive. The kill-criteria eval gate (>= 40% pass in 60 days)
  effectively demands Sharpe ~1.5-2, far above the economic bar (~0.5). ADOPTED as kill criteria v5 (owner
  delegated the call): same edge gates, eval gate replaced by money-model EV >= +$150/eval (list fee).
  Files: results/studies/lucid_economics/.
- 2026-09-27 DAY-HOLD study (exploration, frozen protocol, 3 fixed rules, 18:00 reopen -> 16:44 flat): NO CANDIDATE
  by the pre-set bar (full-period Sharpe >= 0.5). Always long: Sharpe 0.44 (halves 0.62/0.52), EV +$246/eval;
  long above 200-day avg: 0.49, +$308/eval; 120-day momentum L/S: 0.09. Costs stop mattering at day holds; what's
  left is the Nasdaq's drift (a market bet, loses in 2011/2018/2022-type years: 2022 bootstrap -$75..-$115/eval).
  Closed, no variants. Files: results/studies/day_hold/. Scoreboard: 17 families + 1 basket + 2 explorations, 0 PASS.
- 2026-09-27 BREADTH (batch 6), designed and frozen BEFORE any ES/RTY data: quotes (1m, 2010-06-06..2025-09-01)
  ES $29.54, RTY $11.51, ZN $22.96, GC $51.76, CL $287.58; MNQ bbo-1m 2019-05..2026-08 $11.36. Lucid's approved list
  (help center "Approved Products and Commissions"): index ES/MES NQ/MNQ RTY/M2K YM/MYM NKD, currencies, CL/MCL QM QG
  NG, metals GC/MGC SI/SIL HG PL, grains/meats - NO treasuries (ZN out). Lucid commission $0.50/side for MNQ/MES/M2K
  ($1.75 minis) vs our $0.85 - roughly offsets the under-modelled spread, so MNQ bbo waits. Buy: RTY then ES
  ($41.05 of $49.53). Research series ESX (ES costed as MES) and RTYX (RTY as M2K): `data alias --name ESX --src ES`.
  Families orb_x / noise_area_x / nr_breakout_x = the three weakly positive NQ families, code/grid/ablations
  unchanged. Candidate rule fixed now: PASS (v5) on one market AND positive stitched-test net on the other. Vault for
  them = ES/RTY 2025-09 onward (not downloaded). Run each only with --symbol ESX and --symbol RTYX (not `lab run all`).
- 2026-09-28 ES + RTY bought ($11.51 + $29.54 credit; $8.48 left). RTY on CME only exists from 2017-07 (8 years).
  BUG FOUND + FIXED: contract codes carry one year digit (ESH0 = Mar 2010 AND Mar 2020); over a 15-year download the
  builder stopped at ESZ9 (2019-12). continuous.resolve_codes now reads each row's decade from its own timestamp and
  splits a code seen 6+ years apart into 2-digit names (ESM10/ESM20); one-decade codes (NQ, MNQ, RTY) keep their names.
  Also: the validator now accepts a huge move on a roll bar when the builder proved that roll exact (ES 2020-03-16,
  COVID; stored as symbol=X/meta.json verified_rolls). ES rebuilt free: 5,321,121 bars 2010-06..2025-08, 61 rolls,
  worst residual 0.25 pts. Tests: tests/test_phase1.py (decade codes, verified roll moves).
- 2026-09-28 BATCH 6 RESULTS (breadth replication, frozen before the data): 0 PASS, no candidate by the pre-set rule.
  ESX (tests 2012-11..2025-08): orb_x FAIL (-$3.63/trade, t -0.87), nr_breakout_x FAIL (-$9.17, t -1.26),
  noise_area_x INCONCLUSIVE (838 trades, +$4.64/trade, t 1.52, PF 1.17, nulls 100%, money gate +$238/eval, but
  DSR 0.33, PBO 0.83, robustness 56%; profit is 2021-2025 and LONG side only: longs +$10.29 t 2.39, shorts -$1.29).
  RTYX (tests 2020-2025): orb_x FAIL (-$5.53), nr_breakout_x FAIL (-$4.99), noise_area_x FAIL (+$1.94, t 0.43,
  nulls 86-88%). Reading: noise-area momentum is the only idea with the same sign on NQ, ES and RTY, but it carries
  the same signature as every near-miss so far - long-side, 2021+ regime, high PBO - i.e. most likely the post-2021
  intraday upward drift, not a durable edge. Scoreboard: 20 families (26 evaluations) + 1 basket + 2 explorations,
  0 PASS.
- 2026-09-28 SCREEN500 (owner's idea: push ~500 strategies through the tests, survivors through every fail-safe).
  Valid form = screen then confirm on years the screen never saw. scripts/screen500.py + propfarm/strategies/screen.py
  + results/studies/screen500/protocol.md: 500 rules drawn with seed 20260928 from a 28,512-rule grammar (orb, mom,
  gap, vwap, pdhl, tod x follow/fade x filters x stops x targets x exits). Round 1 2010-2017 NQ+ES (pooled daily
  t >= 2, both nets > 0); round 2 2018-2025 NQ+ES+RTY (pooled t >= max(2, Bonferroni), all nets > 0, beats >= 95%
  of same-session time_shift and day_shuffle nulls on GROSS $/trade). Independent review before freezing: no
  lookahead (full 500-rule audit), 2 MAJOR + 6 MINOR fixed pre-freeze (bounded time_shift, pinned code/config hashes,
  single run, limit entries costed as market, finite-rep nulls, bar floor). Frozen 2026-09-28 07:13 UTC (protocol
  954be707, rules ec1667b2); disclosure: 3 rules were smoke-tested on ES 2018+ before freezing (all lost).
  RESULT: NOTHING CONFIRMED - 0 of 500 survived round 1 (best pooled t 0.73; 493 of 500 lost money after costs, 417
  significantly; median t -4.0). Before costs (post-hoc, descriptive): median -$0.16/trade, t centred at -0.2 - zero
  signal, the ~$3 round trip is the whole loss. Mass screening simple intraday rules on NQ/ES finds nothing because
  there is nothing systematic to find at this level. Scoreboard: 20 families (26 evaluations) + 500-rule screen +
  1 basket + 2 explorations, 0 PASS.
- 2026-09-28 CHANGE OF DIRECTION (owner: "don't be stuck repeating something that obviously has no edge"). 526 intraday
  price-pattern tests say that class is dead on NQ/ES/RTY. New rule: every hypothesis must name WHO pays us and why
  (a risk premium or a forced flow), and prefer day holds (18:00 reopen -> 16:44 flat) where costs are ~1% of the daily
  move. Framework: Family.nulls lets a day-hold family declare its nulls up front (no time_shift; default unchanged,
  old spec hashes unchanged). Free daily cross-asset signals via Yahoo (config/data.yaml regime: VIX, VIX3M, DXY,
  TNX, TLT, HYG, SPY).
- 2026-09-28 batch 7 panic_reversal@v1 (Nagel 2012 liquidity-provision reversal: long the Lucid day after a >= k-sigma
  down session, optionally only in high-vol regimes): NQ INCONCLUSIVE (131 trades, +$62/trade, t 1.39, PF 1.70,
  day_shuffle 100%, but DSR 0.22 and money gate +$21/eval - lumpy: 2019/2024/2025 carry it); ES FAIL (t 0.56, nulls
  86/76%); RTY FAIL (-$10.25/trade). Not a candidate (needed PASS on one + positive on both others).
- 2026-09-28 DROPPED before spending: diversified trend-following across Lucid products. Lucid's daily flat forces a
  round trip every day; cost/daily-sigma x sqrt(252) = Sharpe lost per position: MNQ ~0.09, MGC ~0.13, MES ~0.16,
  M2K ~0.22, MCL ~0.26, full-size FX ~0.2-0.35, grains ~0.75 - most or all of a per-market trend edge (~0.2-0.4).
  On equity indices trend = the already-measured long bet (day_hold study). No ohlcv-1d purchase; credit stays $8.48.
- 2026-09-28 BATCH 8 month_end_rebalance@v1 DESIGNED + FROZEN before the SPY/IEF data existed here (spec hash
  865db85efcf81416): Harvey, Mazzoleni & Melone 2025 (NBER w33554) rebalancing flow - fixed-weight 60/40 funds sell
  stocks at month-end after stocks beat bonds, buy after they lagged. Equity side only (Lucid has no Treasuries).
  Signal = 60/40 SPY/IEF stock-weight drift since the previous month-end (dividend-adjusted Yahoo, closes before the
  session only); trade the last 3|5 NYSE days against it, optional first-session-of-month unwind, min |dev| 0|0.5pp;
  18:00 reopen -> 16:44 flat. 8 variants; ablations sig=none (always long same days), window=23 (no month-end timing).
  Nulls day_shuffle + random_direction. Candidate rule (same as batch 7): PASS v5 on one of ESX/MNQX/RTYX AND
  positive stitched-test net on the other two. Independent pre-freeze review: no lookahead; fixed pre-freeze: NYSE
  holiday sessions skipped (fixed NYSE calendar in rebalance.py), unwind checked before window (clean window=23
  ablation), stale (> 7 days) or anchor-less external data never trades, coverage check in evaluate/confirm, ext data
  hashes in verdict + vault fingerprints, regime series carry meta.json source=yahoo_regime (lab refuses others;
  equities fetch refuses regime names). Framework: Context.ext (external daily series, row dated D = D's 16:00 ET
  close; poisoned/truncated by the audit), Family.ext (in the spec only when used), lab.data.read_ext/load_ext.
  panic_reversal retired. Tests 133.
- 2026-09-28 BATCH 8 RESULT month_end_rebalance@v1: FAIL on all three (ESX -$1.50/trade t -0.16, nulls 63/56%, money
  gate -$115; MNQX +$13.95 t 0.83, nulls 80/86%; RTYX -$8.24 t -0.64). NYSE calendar matched every SPY date
  2010-2025 before the run. Post-hoc descriptive: both legs have the paper's sign but t ~1 - the paper's edge is in
  the stock-minus-bond spread, which Lucid can't trade. Retired. Scoreboard: 22 families (32 evaluations) + 500-rule
  screen + 1 basket + 2 explorations, 0 PASS. Files: results/studies/month_end_rebalance/.
- 2026-09-28 BATCH 9 macro_announcement@v1 (Savor & Wilson 2013 announcement premium + Lucca & Moench 2015 pre-FOMC
  drift; long the Lucid session containing a scheduled CPI / jobs / FOMC release, exit at the flat or 5 min before
  the release; calendar config/macro_calendar.yaml from BLS archives + federalreserve.gov, research-period calendar
  frozen by hash in the spec, spec 17c7bedae4b98ed1; independent pre-freeze review, 3 minor fixes pre-run): FAIL x3.
  ESX +$4.20/trade t 0.53, day_shuffle 65%; MNQX +$5.23 t 0.42, 56%; RTYX -$0.54. Long on EVERY day earned the same
  (ES +$4.02, NQ +$6.24): announcement days are not special in 2012-2025. Retired. Files: results/studies/macro_announcement/.
- 2026-09-28 STOP POINT (told to the owner in advance): if batch 9 failed, recommend PAUSING the Lucid bot research.
  Final scoreboard: 23 families (35 evaluations) + 500-rule screen + 1 basket + 2 explorations + order-flow pilot,
  0 PASS. What the evidence says: simple intraday price rules on NQ/ES/RTY earn ~0 before costs; documented premia
  either need instruments Lucid bans (bonds, spreads, multi-asset books), die on the daily round trip, or reduce to
  the long equity drift (day_hold study: Sharpe ~0.44-0.49, missed its own bar, loses in 2022-type years). Keep: the
  lab, data, ledger, money model. Reopen only with a genuinely new information source, frozen before looking.
- 2026-09-28 FOUND (screen1500 pre-freeze review): stored futures are DIFFERENCE back-adjusted (d1 has `adj`; real
  price = close - adj; MNQX 2010-06 adj +3,477 on a real ~1,797, ES +372.5). Point P&L is exact, but PERCENT features on
  the stored closes are distorted in early years (NQ 2010 log returns ~0.35x; drawdown/near-high ratios; Days.sig_pct
  drifts). Earlier families that used percent features on d1 (e.g. panic_reversal's z is a ratio, mostly unaffected;
  sig_pct filters) carried this noise - all are retired and failed; no verdict re-opened. Also: MNQX research-period
  `adj` still includes 998 pts from vault-period rolls (levels only). New code must use real-price returns
  (wide._real_lr).
- 2026-09-29 SCREEN1500 (owner: "1500 more strats, all different, outside the box"): propfarm/strategies/wide.py +
  scripts/screen1500.py + results/studies/screen1500/. 93 non-chart conditions (calendar incl. moon/DST/OPEX/holidays/
  macro days; own-market state on REAL-price returns; VIX level/jumps/term structure, DXY, TNX, TLT, HYG, stock-bond
  correlation; Nasdaq-vs-S&P; Asia/overnight/Europe/morning moves) x long/short x 8 windows; 500 singles + 1000 pairs,
  seed 20260929. Same two-round design as screen500 (Bonferroni round 2, day_shuffle + random_direction nulls on gross,
  1000 reps). Independent pre-freeze review (found the back-adjustment issue above; all fixed pre-freeze), audit 0
  failures (1500 rules x 52 cutoffs), fast path == engine. RESULT: NOTHING CONFIRMED. Round 1: 5/1500 survive (median
  t -1.15; median gross -$0.04/trade). Round 2 bar t 2.33: best = rule 1213 (long overnight when above 50-day avg AND
  VIX in its top 20%): t 2.26, NQ/ES/RTY all positive, nulls 100/99.9% - a near-miss, NOT a candidate by the frozen
  rules; only forward (paper) data could test it cleanly. Scoreboard: 23 families (35 evaluations) + 2,000 screened
  rules + 1 basket + 2 explorations + order-flow pilot, 0 PASS. Tests 145.
- 2026-09-29 OWNER CHOSE: (1) new information and (3) paper-trade the screen1500 near-miss.
  (3) FORWARD PAPER TEST of rule 1213 (scripts/forward_1213.py, results/forward/paper_1213_protocol.md, ledger family
  paper_1213@v1): free Yahoo data on the owner's PC, weekday Task Scheduler run ~17:40 ET, explicit quarterly
  contracts (NQZ26.CME...), research engine + costs, append-only CSVs, verdict latched: night-based t; early stop at
  30+ trades if t <= -1; decision at 60 trades (PROMISING needs mean > 0 and night-t >= 1.65). First session
  2026-09-30. ~1.5-2 years to a decision. Independent review before start (3 MAJOR fixed: correlated-trade t,
  unlatched verdict, Yahoo roll gap).
  (1) BATCH 10 gamma_momentum@v1 (propfarm/strategies/gamma.py): Baltussen, Da, Lammers & Martens 2021 - the previous
  close -> 15:30 move continues into 16:00 on days after S&P dealers were SHORT gamma; the unconditional version
  (late_day_momentum) failed. Gamma = SqueezeMetrics GEX (free, 2011+, published ~05:30 ET next morning):
  `python main.py data fetch --asset gex --symbols all` (or `data import-gex --file DIX.csv`). 8 variants (neg | low20
  x thr 0 | 0.25 x entry 15:30 | 15:45), exit 16:00, ablation gamma=any; nulls day_shuffle + random_direction;
  ESX primary, MNQX, RTYX; same candidate rule. Frozen before the GEX data existed here. Independent review: no
  lookahead; fixed pre-run: early-close previous close, 7-day staleness guard, ablation on the same GEX sessions,
  strict GEX file validation. FRAMEWORK FIX from that review: the lab audit could not see leaks in external series
  (poison only scaled values, so a sign never flipped; GEX treated as known at 16:00 instead of 05:30 next day). Now
  poisoned rows are redrawn from the series itself, registry.EXT_AVAIL gives GEX its real publication time, and the
  audit adds cutoffs 1 minute after the 15:30/15:45 decision clocks; a planted GEX leak went from 0 to 12-27 failures.
- 2026-09-29 RESULTS after the owner said "test until a proven edge; don't come back until it's real":
  * VAULT LOOK rule 1213 on MNQ 2025-09..2026-08 (exceptional, pre-registered, vault_log.json): fired on only 3 of 252
    sessions (+$2,044) - label SUPPORTS by the pre-set bar, but 3 trades carry no weight (no minimum count was set -
    lesson: always set one). The forward paper test will be far slower than planned at that frequency.
  * OVERNIGHT-HOLD study (reopened the drift direction once, disclosed; results/studies/overnight_hold/): NO CANDIDATE.
    In index futures the drift is NOT concentrated overnight (NQ splits ~evenly night/day; ES overnight flat). Note:
    in PERCENT terms whole-day long NQ has Sharpe 0.63 (halves 0.62/0.66) - day_hold's dollar bar (0.44) stands.
  * VAULT LOOK trend-long (day_hold ma200) on MNQ 2025-26 (exceptional, pre-registered): +$6,900, $26.6/day, t 0.67
    ("WEAK"), max DD $8,005 at 1 MNQ; money model on that year +$164/eval list (always-long +$211). Consistent with a
    drift bet, not proof.
  * BATCH 10 gamma_momentum@v1: ESX FAIL (t 0.89), MNQX INCONCLUSIVE (t 1.16, +$8.74/trade, money gate +$280), RTYX FAIL.
    The gamma filter does help (ES -$0.47 -> +$5.03/trade; NQ +$1.03 -> +$8.74) but is far from t >= 2. Retired.
  Scoreboard: 25 families (38 evaluations) + 2,000 screened rules + 1 basket + 3 explorations + 3 vault looks, 0 PASS.
  The only positive-expectancy use of Lucid found is a DRIFT BET (long NQ through the Lucid day, optionally only above
  its 200-day average): ~+$150-310 per eval at the list fee on 2018-2025, ~30-40% pass, loses the fee in 2022-type
  years. It is a bet on the Nasdaq rising, not an edge - owner's decision.
- 2026-09-29 OWNER DIRECTIVES (mission / agentic upgrade / "no edge found != no edge exists" / final research layer):
  two separate tracks (A Lucid funded, B $200-500 personal); data-coverage audit first; revisit dealer gamma correctly;
  HARD DATA BUDGET ~$8.48 credit + max $25 cash, $0 if nothing is justified (money rules above still apply). Files:
  docs/data_gap_map.md, docs/research_memory.md (every hypothesis with status), docs/lucid_rules.md re-verified 2026-09-29.
- 2026-09-29 GAMMA AUDIT (gamma_audit@v1, frozen protocol, scripts/gamma_audit.py, results/studies/gamma_audit/):
  G1 mechanism (no costs/selection): last-half-hour slope on the day's move +0.067 on short-gamma days only (ES t 1.63,
  NQ t 1.92; ~0 otherwise; same sign every sub-period, smaller since 2021) -> weakly present, ~23 days/yr, already
  failed as a rule; no new directional rule allowed. G2: GEX improves out-of-sample volatility forecasts beyond HAR +
  VIX (Clark-West t 7.3 ES / 5.9 NQ, R2 +2.1% / +1.3%).
- 2026-09-29 GAMMA RISK (gamma_risk@v1, frozen, scripts/gamma_risk.py, results/studies/gamma_risk/): G2b - with free
  variables (last-day and 5-day return, drawdown from 1-yr high, VIX/VIX3M) GEX adds NOTHING (CW t 1.27 / -0.13); the
  free variables add 3x what GEX did -> raw option-chain reconstruction NOT justified ($0). G3 - skipping the top-fifth
  forecast-risk days on the Lucid drift bet: +$140/eval overall (block bootstrap) but -$73 in 2020-25 -> REJECTED by the
  frozen bar; skipped days carry 57% of the 100 worst days but earn MORE drift (risk premium). GEX adds $0 over the
  simpler forecast. Gamma line CLOSED. Independent review: 0 MAJOR; MINOR fixed in the record - G3 re-scaled NET P&L
  (costs inflated early years); re-run with gross-only scaling changes no decision (ledger corrections.jsonl).
  Descriptive (gross scaled, costs not): at today's NQ (~30,600) the always-long drift bet is ~+$200-250/eval list,
  +$285-315 discounted, pass ~34% (2014-25 / 2018-25 history); 2022 alone ~-$166.
  Verdict: STOP CONDITION A for Track A edge research ("no robust edge found in the tested opportunity set"); Track B
  is capital-limited (docs/research_memory.md). Two free, low-prior checks remain (futures basis/leverage demand, COT).
- 2026-09-29 OWNER: "see if YOU have an edge; try long shots; tell me what data you need" + a video method (keep a
  strategy library, trade what performed best in the last week/month). (1) ROTATION (rotation@v1, frozen,
  scripts/study_rotation.py, results/studies/rotation/): weekly top-5 of the screen500 / screen1500 libraries by
  trailing 5/20/60-session P&L (+ 6-month-profitable filter), NQ/ES 2010-12..2025-08, rule P&L matrices equal to the
  screens' own numbers: NO EDGE - 0/16 even positive (ES t -3.9..-6.0, NQ -0.05..-2.2); rank persistence exists but in
  the LOSERS (busy rules keep paying costs), recent winners revert; worse than random picks in L2. (2) CLAUDE AS THE
  TRADER (claude_calls@v1, results/forward/claude_calls_protocol.md, grader scripts/forward_claude.py + tests): a
  scheduled cloud task (Sun-Thu 17:05 ET, bound to the owner's PC, trig_01HVLxwGawQpjyks4JzJCJFu) writes one call
  file per Lucid session (long/short/flat, confidence, reason) into results/forward/claude_calls/ before the 18:00
  reopen; the PC grader (run after forward_1213.py) fills 1 MNQ 18:00 -> 16:44 with the research engine and grades
  skill = call - always-long; early stop at 30 calls if t <= -1, decision at 60 (t >= 1.65), confirm at 120 (t >= 2).
  (3) BASIS (basis@v1, frozen, scripts/study_basis.py + scripts/fetch_basis_inputs.py): HMV 2023 leverage-demand basis
  (ln(F/S)/T + q - r, z vs trailing year) -> next-20-day returns and a long/flat Lucid rule; waiting for the free Yahoo
  fetch on the PC (^GSPC ^NDX ^IRX, SPY/QQQ dividends; sandbox cannot reach Yahoo).
- 2026-09-29 BLIND TRADER TEST (claude_blind@v1, frozen, scripts/claude_blind.py, results/studies/claude_blind/): 400
  blinded snapshots (no dates/levels/name; 60 daily bars + last session 30-min bars + VIX rank/changes), 20 fresh
  Claude agents x 20, judgment only. NO EVIDENCE of skill: long 387 / flat 10 / short 3; skill vs always-long -0.29
  bp/call t -0.27, 45th percentile of random re-assignment; 13 deviations 5 right / 8 wrong. Descriptive: Claude's
  confidence is anti-correlated with the next session (conf 3 -14 bp, conf 1 +14 bp, t -1.6) - calm uptrends feel
  safe but fear pays (same as gamma_risk G3). Flaw found by an agent: nearby same-market episodes in one batch can
  expose an outcome (60 exposed; excluding them t +0.08) - future batches keep them >= 90 days apart.
- 2026-10-03 LUCID PLAY (lucid_play@v1; protocol written 09-29, logged 10-03 before code; scripts/study_lucid_play.py,
  results/studies/lucid_play/): real 1m NQ paths 2011-25 at NQ 30,590, eval/funded policies (1-micro hold vs bracket
  sized from account state), select 2011-18, validate 2019-25. ZERO-EDGE: NO STRUCTURAL EDGE (best +$60/eval list,
  +$137 discounted; naive -$27). DRIFT: BETTER PLAY - eval bracket (TP = rest of target, SL $600, 10 micros, pass 43%
  in ~4 days) + funded 1-micro long, payouts at cap: +$291/eval list vs +$181 naive (+$367 discounted). Caveat: Lucid
  may treat all-or-nothing eval brackets as gambling - verify before use.
- 2026-10-03 LIQUIDITY (liquidity@v1, frozen, scripts/study_liquidity.py, results/studies/liquidity/): ICT/TJR sweeps of
  PDH/L, overnight, Asia (20-24 ET), London (02-05 ET) levels 09:30-12:00, reclaim vs acceptance, 2R bracket: gross ~0R
  in all 8 cells on NQ and ES (hit 25-33%), net -0.1..-0.8R (tight stops vs costs); SMT/equal/early/trend subsets
  nothing. "Reversal times": extremes cluster at 09:30/10:00 but fading into them loses gross. NOTHING CONFIRMED.
- 2026-10-03 VRP check (descriptive): VIX > next-21-day realized ES vol on 84% of days 2010-25 (+3.7 pts) -> option
  buyers pay a premium on average; matters only for Track B (Lucid has no options).
- 2026-10-03 Handoff ZIP for ChatGPT (scripts/make_handoff.py, research period only, vault withheld): first build
  256 MB; a rebuild was BLOCKED by the safety classifier as possible data exfiltration - waits for Iso's explicit OK.
  Claude-calls scheduled task was auto-suspended (PC offline 09-30); re-enabled trig_01S16gvNxEyrQnom1Uyytzjs; the old
  trigger trig_01HVLxwGawQpjyks4JzJCJFu (no folder access) is disabled - Iso can delete it.

# Quant Prop Farm V2

Owner: Iso (operator). Claude = architect/builder. Goal: find strategies with real, cost-adjusted,
out-of-sample edge, simulate prop evals (primary: Lucid 50K Flex) before paying, then paper -> live.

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

## Layout
- `propfarm/data/` sources, continuous, validate, resample, sessions, store, pipeline
- `propfarm/costs.py` cost model (futures ticks+commission; crypto bps+funding)
- `propfarm/billing.py` local Databento credit ledger
- `propfarm/engine/` backtest (1m execution, conservative fills), metrics (DSR, CSCV PBO), research runner
- `propfarm/farm/simulator.py` + `config/firms.yaml` prop eval rules (Lucid 50K Flex)
- `propfarm/strategies/` signal generators: session.py (orb, intraday_momentum, open_fade), iv_walls, sweep_reclaim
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
- All data we hold (2025-09-01..2026-08-31) is now VAULT. Research needs 2019-05..2025-08 history (Iso to approve).

## Environment note
The Claude cloud sandbox cannot reach market-data vendors; downloads run on the operator's machine,
then parquet is used anywhere.

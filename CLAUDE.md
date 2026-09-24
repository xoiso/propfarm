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

## Layout
- `propfarm/data/` sources, continuous, validate, resample, sessions, store, pipeline
- `propfarm/costs.py` cost model (futures ticks+commission; crypto bps+funding)
- `main.py` CLI; `tests/` pytest (synthetic Databento-shaped data)

## Phase status
- Phase 1 data + costs: code done, tests pass on synthetic data; real-data gate pending (needs Databento key / data from operator machine).
- Phases 2-6: not started.

## Environment note
The Claude cloud sandbox cannot reach market-data vendors; downloads run on the operator's machine,
then parquet is used anywhere.

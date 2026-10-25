# sigma_confluence@v1 - protocol (frozen 2026-10-25, before any real-data run)

Why: owner (Iso) pointed out the lab never tested stdev bands and key levels COMBINED, the way discretionary traders
use them. iv_walls = bands alone (INCONCLUSIVE), iso_levels / sweep_reclaim / liquidity = levels alone (FAIL).

Hypothesis, grid (32 variants) and ablations: see propfarm/strategies/confluence.py and the registry entry.
Ablations: need=level (levels alone), need=band (bands alone) - the combination only counts if it beats both.

Run on the PC (data/parquet present), in this order, nothing else:
    python main.py lab audit                       # must report 0 failures
    python main.py lab run sigma_confluence        # MNQX 2010-2025 walk-forward
    python main.py lab run sigma_confluence --symbol ESX
    python main.py lab run sigma_confluence --symbol RTYX

Candidate rule (same as batches 7-10): PASS under kill criteria v5 on one market AND positive stitched-test net
expectancy on the other two. The vault is NOT opened before a walk-forward PASS (`lab confirm --one-look` only).
Any change to the grid, levels, tolerances or exits = new family version = new trials. A FAIL is a FAIL.
Money rule: this study needs no data purchase ($0).

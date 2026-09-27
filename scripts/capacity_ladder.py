"""Current trading-cost ladder by size (capacity model, propfarm/farm/capacity.py). Free, no downloads.
Uses Jun-Aug 2025 (latest pre-vault months with both NQ book and NQ trade volume).

    python scripts/capacity_ladder.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from propfarm.data import store  # noqa: E402
from propfarm.farm import capacity as C  # noqa: E402

OUT = ROOT / "results" / "studies" / "capacity"
A, B = pd.Timestamp("2025-06-01", tz="UTC"), pd.Timestamp("2025-09-01", tz="UTC")
MNQ_COMM_RT = 2 * 0.85  # USD per micro round trip, config/execution.yaml
NQ_COMM_RT = 2 * 2.25
BASE_RT_PTS = 2 * 0.5 * C.TICK  # what backtests charge now: half of a 1-tick spread per side


def main():
    book = store.read("NQ_BBO", "1m").loc[A:B - pd.Timedelta("1min")]
    fl = store.read("NQ_FLOW", "1m").loc[A:B - pd.Timedelta("1min")]
    px = store.read("MNQX", "1m").loc[A:B - pd.Timedelta("1min")]
    prof = C.liquidity_profile(book, fl["buy_vol"] + fl["sell_vol"], px["close"], px["volume"])
    lad = C.ladder(prof)
    OUT.mkdir(parents=True, exist_ok=True)
    prof.to_csv(OUT / "liquidity_profile_2025_06_08.csv")
    lad.to_csv(OUT / "cost_ladder_2025_06_08.csv")

    pooled = lad[[c for c in lad.columns if not c.endswith(" own")]]
    own = lad[[c for c in lad.columns if c.endswith(" own")]]
    rows = []
    for label in lad.index:
        inst = C.SIZES[label][0]
        pts_mid = float(pooled.loc[label].median())
        pts_open = float(pooled.loc[label, "09:30"])
        pts_own = float(own.loc[label].median()) if inst == "MNQ" else float("nan")
        usd_pt = 2.0 if inst == "MNQ" else 20.0
        comm = MNQ_COMM_RT if inst == "MNQ" else NQ_COMM_RT
        rows.append({"size": label, "slip_rt_pts_typical": pts_mid, "slip_rt_pts_0930": pts_open,
                     "slip_rt_pts_mnq_own_book": pts_own,
                     "usd_per_contract_rt_typical": comm + pts_mid * usd_pt,
                     "vs_backtest_model_pts": pts_mid - BASE_RT_PTS})
    tab = pd.DataFrame(rows).set_index("size")
    print(prof.round(2).to_string())
    print(tab.round(2).to_string())

    lines = ["# Trading cost by size — NQ/MNQ, RTH, Jun-Aug 2025 (capacity model v1)", "",
             "Market order in and out, spread + market impact, per contract. Commission added in the USD column.",
             f"Backtests currently charge {BASE_RT_PTS:.2f} pts round trip for spread (1-tick spread assumption).", "",
             "| size | round-trip slippage, typical bucket (pts) | at 09:30 (pts) | MNQ own-book view (pts) | all-in USD per contract | extra vs backtest model (pts) |",
             "|---|---|---|---|---|---|"]
    for s, r in tab.iterrows():
        own_s = "—" if r.slip_rt_pts_mnq_own_book != r.slip_rt_pts_mnq_own_book else f"{r.slip_rt_pts_mnq_own_book:.2f}"
        lines.append(f"| {s} | {r.slip_rt_pts_typical:.2f} | {r.slip_rt_pts_0930:.2f} | {own_s} | "
                     f"${r.usd_per_contract_rt_typical:.2f} | +{r.vs_backtest_model_pts:.2f} |")
    lines += ["", "Liquidity per 30-minute bucket (medians; sigma = std of 1-minute price changes):", "",
              "| bucket | half spread (pts) | best-level size (NQ) | NQ volume/min | MNQ volume/min | sigma 1m (pts) |",
              "|---|---|---|---|---|---|"]
    for b, r in prof.iterrows():
        lines.append(f"| {b} | {r.half_spread_pts:.2f} | {r.l1:.0f} | {r.vol_1m:.0f} | {r.get('mnq_vol_1m', float('nan')):.0f} | {r.sigma_1m:.2f} |")
    lines += ["", "Assumptions: see propfarm/farm/capacity.py (square-root impact Y=1, book levels of equal size, "
              "MNQ pooled = micros/10 against the NQ book). The MNQ own-book view uses MNQ's own minute volume. "
              "No MNQ quotes yet: MNQ's real spread is the main unknown."]
    (OUT / "cost_ladder.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()

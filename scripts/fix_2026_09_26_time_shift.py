"""One-off, reproducible correction (2026-09-26).

The 'time_shift' placebo moved entries up to 180 min EARLIER while keeping each trade's direction. For breakout
strategies the direction is decided by a move that had not happened yet at the earlier time, so the placebo saw the
future (on real ORB trades it made $52/trade vs $9.75 real; on a random walk +$12/trade). It was biased the other
way for fades. Fixed in pipeline._null_runs (forward shifts only) + tests/test_lab.py regression test.

This script re-measures ONLY that placebo on the already-saved stitched-test trades of the 5 v2 runs and re-applies
the frozen verdict rules. Nothing is re-selected, so no new trials. Originals are kept; corrections are appended to
results/ledger/corrections.jsonl and each run folder gets verdict_corrected.json + a correction note in report.md.
Usage: python scripts/fix_2026_09_26_time_shift.py
"""
from __future__ import annotations

import json
import sys
import zlib
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from propfarm.engine.fast import ExecConfig, Market  # noqa: E402
from propfarm.lab import ledger  # noqa: E402
from propfarm.lab.data import load_research  # noqa: E402
from propfarm.lab.execution import ExecutionModel  # noqa: E402
from propfarm.lab.pipeline import _null_runs, verdict  # noqa: E402

RUNS = ["20260926T231919Z_orb_v2", "20260926T232053Z_intraday_momentum_v2", "20260926T232114Z_open_fade_v2",
        "20260926T232137Z_iv_walls_v2", "20260926T232210Z_sweep_reclaim_v2"]


def main() -> None:
    done = {r["run_id"] for r in ledger.read("corrections.jsonl")}
    m1, _ = load_research("MNQ")
    em = ExecutionModel.load("MNQ")
    recs = []
    for run in RUNS:
        if run in done:
            print(f"{run}: already corrected, skipping")
            continue
        d = ROOT / "results" / "runs" / run
        ev = json.loads((d / "verdict.json").read_text())
        fam = ev["provenance"]["family"]
        pre = json.loads((ROOT / "results" / "prereg" / f"{fam}.json").read_text())
        rc, kc = pre["research_config"], pre["kill_criteria"]
        oos = pd.read_csv(d / "oos_trades.csv", parse_dates=["entry_time", "exit_time"])
        mkt = Market(m1, ExecConfig(qty=int(kc.get("prop_hard_constraints", {}).get("contracts_micros", 1))))
        base = _null_runs("time_shift", oos, pd.Index([]), mkt, em, rc["nulls"]["reps"],
                          rc["nulls"]["seed"] + zlib.crc32(b"time_shift") % 1000)
        base = base[base == base]
        old = ev["nulls"].get("time_shift")
        new = float((base < oos.net_pnl.mean()).mean()) if len(base) else float("nan")
        ev["nulls"]["time_shift"] = new
        ev["regimes"] = pd.DataFrame(ev["regimes"])
        v, fails, gaps = verdict(ev, kc)
        out = {k: x for k, x in ev.items() if k != "regimes"}
        out.update(regimes=ev["regimes"].to_dict("records"), verdict=v, fail_reasons=fails, pass_gaps=gaps,
                   correction="time_shift placebo re-measured with forward-only shifts (2026-09-26)")
        (d / "verdict_corrected.json").write_text(json.dumps(out, indent=2, default=str))
        with (d / "report.md").open("a") as f:
            f.write(f"\n## Correction 2026-09-26 (time_shift placebo bug)\nThe original time_shift placebo leaked the "
                    f"future (moved entries earlier). Re-measured on the same test trades with forward-only shifts: "
                    f"time_shift {old:.0%} -> {new:.0%}. Verdict under the frozen rules: **{v}** (was {ev['verdict']}).\n"
                    + "".join(f"- {r}\n" for r in (fails or gaps)))
        recs.append({"run_id": run, "family": fam, "kind": "measurement_fix", "field": "nulls.time_shift", "old": old,
                     "new": new, "null_mean_per_trade": float(base.mean()) if len(base) else None,
                     "verdict_old": ev["verdict"], "verdict_new": v, "reasons_new": fails or gaps,
                     "note": "no re-selection; not a new trial"})
        print(f"{fam}: time_shift {old:.0%} -> {new:.0%} (null mean ${base.mean():.2f}/trade vs real "
              f"${oos.net_pnl.mean():.2f}) | verdict {ev['verdict']} -> {v}")
    if recs:
        ledger.append("corrections.jsonl", recs)


if __name__ == "__main__":
    main()

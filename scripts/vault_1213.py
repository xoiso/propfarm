"""One-look vault test of screen1500 rule 1213 on MNQ (protocol: results/studies/vault_1213/protocol.md). Runs ONCE."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from propfarm.data import store  # noqa: E402
from propfarm.engine import vault  # noqa: E402
from propfarm.engine.backtest import ExecConfig  # noqa: E402
from propfarm.engine.fast import Market, simulate_fast  # noqa: E402
from propfarm.lab import ledger  # noqa: E402
from propfarm.lab.data import read_ext  # noqa: E402
from propfarm.lab.execution import ExecutionModel  # noqa: E402
from propfarm.lab.provenance import code_hash, data_hash, sha, text_bytes  # noqa: E402
from propfarm.strategies import wide  # noqa: E402
from propfarm.strategies.common import Days, asof_before, frame  # noqa: E402
from propfarm.strategies.rebalance import nyse_open  # noqa: E402

OUT = ROOT / "results" / "studies" / "vault_1213"
CID = "rule1213_mnq_2026_09"


def _t(x):
    return float(np.sqrt(len(x)) * x.mean() / x.std(ddof=1)) if len(x) > 1 and x.std(ddof=1) > 0 else float("nan")


def main() -> None:
    if any(e.get("candidate_id") == CID for e in vault.log()):
        raise SystemExit("already opened once - never again")
    hp = sha(text_bytes(OUT / "protocol.md"))
    ledger.append(ledger.TRIALS, [{"family": "vault_1213@v1", "stage": "vault-look", "protocol_sha256": hp,
                                   "script_sha256": sha(text_bytes(Path(__file__))), "code_hash": code_hash()}])
    m1, d1 = store.read("MNQX", "1m"), store.read("MNQX", "1d")
    vix = read_ext(["VIX"])["VIX"]
    days = Days(m1, d1)
    D = pd.DatetimeIndex(days.days)
    above = wide.own_features(days, d1)["above_ma50"]
    vx = wide._naive(vix["close"])
    vix_hi = asof_before(wide._prank(vx), D).to_numpy() >= 0.8
    start = pd.Timestamp(vault.config()["start"])
    inv = (D >= start) & nyse_open(D) & (days.pos("18:00") >= 0)
    t_in, t_out = days.ts("18:00"), days.ts("09:25")

    def run(mask):
        rows = [{"time": t_in[i], "direction": 1, "entry": "market", "stop": -1e9, "target": 1e9, "exit_time": t_out[i]}
                for i in np.flatnonzero(mask) if not (pd.isna(t_in[i]) or pd.isna(t_out[i]))]
        return simulate_fast(Market(m1, ExecConfig(qty=1, flat_et="16:44")), frame(rows), ExecutionModel.load("MNQ"))

    rule, base = run(inv & above & vix_hi), run(inv)
    x = rule["net_pnl"].to_numpy(float)
    verdict = ("SUPPORTS" if x.mean() > 0 and _t(x) >= 1.3 else "NEUTRAL" if x.mean() > 0 else "CONTRADICTS") \
        if len(x) else "NO TRADES"
    b = base["net_pnl"].to_numpy(float)
    res = {"candidate_id": CID, "opened_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "exceptional": "rule did not pass screen1500; owner asked for faster unseen-data evidence (2026-09-28)",
           "protocol_sha256": hp, "data_hash_m1": data_hash(m1), "data_hash_vix": data_hash(vix),
           "vault_sessions": int(inv.sum()), "rule": {"trades": len(x), "net": float(x.sum()),
                                                     "mean": float(x.mean()) if len(x) else None, "t": _t(x),
                                                     "win_rate": float((x > 0).mean()) if len(x) else None},
           "baseline_always_long_overnight": {"trades": len(b), "net": float(b.sum()), "mean": float(b.mean()),
                                             "t": _t(b)}, "verdict": verdict}
    entries = vault.log()
    entries.append(res)
    vault.LOG.write_text(json.dumps(entries, indent=2, default=str))
    (OUT / "result.json").write_text(json.dumps(res, indent=1, default=str))
    rule.to_csv(OUT / "trades.csv", index=False)
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()

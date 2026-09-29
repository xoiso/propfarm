"""One-look vault test of the day-hold ma200 rule on MNQ (protocol results/studies/vault_trendlong/protocol.md)."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from propfarm.data import store  # noqa: E402
from propfarm.data.sessions import trading_day  # noqa: E402
from propfarm.engine import vault  # noqa: E402
from propfarm.engine.backtest import ExecConfig  # noqa: E402
from propfarm.engine.fast import Market, simulate_fast  # noqa: E402
from propfarm.farm import economics as E  # noqa: E402
from propfarm.farm.simulator import day_table  # noqa: E402
from propfarm.lab import ledger  # noqa: E402
from propfarm.lab.execution import ExecutionModel  # noqa: E402
from propfarm.lab.provenance import code_hash, data_hash, sha, text_bytes  # noqa: E402
from propfarm.strategies.common import Days  # noqa: E402
import study_day_hold as DH  # noqa: E402

OUT = ROOT / "results" / "studies" / "vault_trendlong"
CID = "trendlong_ma200_mnq_2026_09"


def main() -> None:
    if any(e.get("candidate_id") == CID for e in vault.log()):
        raise SystemExit("already opened once - never again")
    hp = sha(text_bytes(OUT / "protocol.md"))
    ledger.append(ledger.TRIALS, [{"family": "vault_trendlong@v1", "stage": "vault-look", "protocol_sha256": hp,
                                   "script_sha256": sha(text_bytes(Path(__file__))), "code_hash": code_hash()}])
    m1, d1 = store.read("MNQX", "1m"), store.read("MNQX", "1d")
    days, em = Days(m1, d1), ExecutionModel.load("MNQ")
    mkt = Market(m1, ExecConfig(qty=1, flat_et="16:44"))
    start = pd.Timestamp(vault.config()["start"])
    vdays = pd.Index([d for d in sorted(set(trading_day(m1.index))) if d >= start])[:-1]
    res = {"candidate_id": CID, "opened_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "exceptional": "drift-harvest bet, not a lab PASS; one look before putting it to the owner",
           "protocol_sha256": hp, "data_hash_m1": data_hash(m1), "rules": {}}
    for rule in ("ma200", "long"):
        t = simulate_fast(mkt, DH.signals(days, d1, rule), em)
        t = t[pd.Index(trading_day(pd.DatetimeIndex(t["entry_time"]))).isin(vdays)]
        dt = day_table(t, vdays)
        x = dt["pnl"].to_numpy(float)
        eq = np.cumsum(x)
        r = {"days": len(x), "trades": len(t), "net": float(x.sum()), "mean": float(x.mean()),
             "t": float(np.sqrt(len(x)) * x.mean() / x.std(ddof=1)), "max_dd": float((np.maximum.accumulate(
                 np.maximum(eq, 0)) - eq).max()), "money": DH.money(dt)}
        if rule == "ma200":
            r["read"] = "CONSISTENT" if r["mean"] > 0 and r["t"] >= 1.0 else ("CONTRADICTS" if r["mean"] <= 0 else "WEAK")
        res["rules"][rule] = r
    entries = vault.log()
    entries.append(res)
    vault.LOG.write_text(json.dumps(entries, indent=2, default=str))
    (OUT / "result.json").write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()

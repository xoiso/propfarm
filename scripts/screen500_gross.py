"""POST-HOC, descriptive only (no decision): round-1 (2010-2017, NQ+ES) results of the 500 screen rules BEFORE costs.
Answers "is there signal that costs eat, or no signal at all?". Writes results/studies/screen500/round1_gross.csv."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from propfarm.data.sessions import trading_day  # noqa: E402
from propfarm.engine.backtest import ExecConfig  # noqa: E402
from propfarm.engine.fast import Market, simulate_fast  # noqa: E402
from propfarm.lab.data import load_research  # noqa: E402
from propfarm.lab.execution import ExecutionModel  # noqa: E402
from propfarm.strategies import screen  # noqa: E402
from propfarm.strategies.common import Days  # noqa: E402

OUT = ROOT / "results" / "studies" / "screen500"
rules = json.loads((OUT / "rules.json").read_text())
lo, hi = pd.Timestamp("2010-06-01", tz="UTC"), pd.Timestamp("2018-01-01", tz="UTC")
env = {}
for mk, sym in (("NQ", "MNQX"), ("ES", "ESX")):
    m1, d1 = load_research(sym)
    td = pd.DatetimeIndex(sorted(set(trading_day(m1.index))))
    env[mk] = (Days(m1, d1), d1, Market(m1, ExecConfig(qty=1, flat_et="16:44")), ExecutionModel.load(sym),
               td[(td >= "2010-06-01") & (td < "2018-01-01")])
rows = []
for r in rules:
    pooled_g, pooled_n, n = None, None, 0
    for mk, (D, d1, mkt, em, days) in env.items():
        s = screen.signals(D, d1, r)
        s = s[(s.index >= lo) & (s.index < hi)]
        t = simulate_fast(mkt, s, em) if len(s) else pd.DataFrame(columns=["gross_pnl", "costs", "exit_time"])
        n += len(t)
        g = (t.groupby(trading_day(pd.DatetimeIndex(t["exit_time"])))["gross_pnl"].sum().reindex(days, fill_value=0.0)
             if len(t) else pd.Series(0.0, index=days))
        pooled_g = g if pooled_g is None else pooled_g.add(g, fill_value=0.0)
    sd = pooled_g.std(ddof=1)
    rows.append({"id": r["id"], "kind": r["kind"], "trades": n, "gross_per_trade": float(pooled_g.sum() / max(n, 1)),
                 "t_gross": float(np.sqrt(len(pooled_g)) * pooled_g.mean() / sd) if sd > 0 else np.nan})
g = pd.DataFrame(rows)
g.to_csv(OUT / "round1_gross.csv", index=False)
print(g["t_gross"].describe().round(2).to_string())
print("t_gross >= 2:", int((g.t_gross >= 2).sum()), " <= -2:", int((g.t_gross <= -2).sum()),
      " median gross $/trade:", round(float(g.gross_per_trade.median()), 2))

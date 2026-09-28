"""Day-hold study (exploration): hold MNQ through the whole Lucid day and translate the result into Lucid money.
Runs exactly the frozen protocol in results/studies/day_hold/protocol.md (refuses if it changed).

    python scripts/study_day_hold.py
"""
from __future__ import annotations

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
from propfarm.farm import economics as E  # noqa: E402
from propfarm.farm.simulator import day_table  # noqa: E402
from propfarm.lab import ledger  # noqa: E402
from propfarm.lab.data import load_research  # noqa: E402
from propfarm.lab.execution import ExecutionModel  # noqa: E402
from propfarm.lab.provenance import code_hash, data_hash, sha, text_bytes  # noqa: E402
from propfarm.strategies.common import Days, asof_before, frame  # noqa: E402

OUT = ROOT / "results" / "studies" / "day_hold"
PROTOCOL = OUT / "protocol.md"
FAR = 1e9
RULES = ["long", "ma200", "mom120"]


def frozen_hash() -> str:
    recs = [r for r in ledger.read(ledger.TRIALS) if r.get("family") == "day_hold@v1"]
    h = sha(text_bytes(PROTOCOL))
    if not recs or h != recs[0]["protocol_sha256"]:
        raise SystemExit("protocol.md missing from the ledger or changed after it was frozen - refusing to run")
    return h


def signals(days: Days, d1: pd.DataFrame, rule: str) -> pd.DataFrame:
    c = d1["close"].copy()
    c.index = c.index.tz_localize(None) if c.index.tz is not None else c.index
    if rule == "long":
        x = pd.Series(1.0, index=c.index)
    elif rule == "ma200":
        x = (c > c.rolling(200, min_periods=200).mean()).astype(float).where(c.rolling(200).count() == 200)
    else:
        x = np.sign(c - c.shift(120)).replace(0, np.nan)
    d = asof_before(x, days.days).to_numpy()          # completed sessions only
    t18 = days.ts("18:00")
    rows = [{"time": t18[i], "direction": int(d[i]), "entry": "market", "stop": -FAR * d[i], "target": FAR * d[i]}
            for i in range(len(d)) if np.isfinite(d[i]) and d[i] != 0 and not pd.isna(t18[i])]
    return frame(rows)


def stats(pnl: pd.Series) -> dict:
    eq = pnl.cumsum()
    sd = pnl.std(ddof=1)
    return {"days": int(len(pnl)), "net_per_day": float(pnl.mean()), "sd_per_day": float(sd),
            "sharpe": float(pnl.mean() / sd * np.sqrt(252)) if sd > 0 else float("nan"),
            "max_dd": float((eq.cummax().clip(lower=0) - eq).max()), "total": float(pnl.sum())}


def money(dt: pd.DataFrame, n: int = 20000) -> dict:
    best = None
    for size in (1, 2, 3):
        for pol in ("asap", "cap"):
            r = E.funnel(n=n, seed=11, sampler=E.bootstrap_days(dt, size), payout_at=pol)
            r.update(size=size, policy=pol)
            if best is None or r["ev_per_eval_discounted"] > best["ev_per_eval_discounted"]:
                best = r
    return {k: best[k] for k in ("size", "policy", "p_pass", "ev_per_eval_discounted", "ev_per_eval",
                                 "payout_to_trader_if_funded", "p_any_payout_if_funded", "days_per_attempt")}


def main():
    h = frozen_hash()
    m1, d1 = load_research("MNQX")
    days = Days(m1, d1)
    all_days = pd.Index(sorted(set(trading_day(m1.index))))[1:-1]
    em = ExecutionModel.load("MNQX")
    mkt = Market(m1, ExecConfig(qty=1, flat_et="16:44"))
    res = {"protocol_sha256": h, "code_hash": code_hash(), "data_hash_m1": data_hash(m1), "rules": {}}
    for rule in RULES:
        t = simulate_fast(mkt, signals(days, d1, rule), em)
        dt = day_table(t, all_days)
        pnl = dt["pnl"]
        stress = dt["pnl"] - 0.5 * t.groupby(trading_day(pd.DatetimeIndex(t["exit_time"])))["costs"].sum().reindex(dt.index).fillna(0)
        idx = pd.DatetimeIndex(dt.index)
        halves = {"2010-2017": stats(pnl[idx < "2018-01-01"]), "2018-2025": stats(pnl[idx >= "2018-01-01"])}
        by_year = {int(y): stats(g) for y, g in pnl.groupby(idx.year)}
        full = stats(pnl)
        r = {"trades": int(len(t)), "cost_per_trade": float(t["costs"].mean()) if len(t) else 0.0,
             "full": full, "stress_x1.5": stats(stress), "halves": halves, "by_year": by_year,
             "exits": t["exit_reason"].value_counts().to_dict() if len(t) else {},
             "money_full": money(dt), "money_2018_2025": money(dt[idx >= "2018-01-01"]),
             "money_2022_only": money(dt[(idx >= "2022-01-01") & (idx < "2023-01-01")])}
        r["candidate"] = bool(full["sharpe"] >= 0.5 and all(v["sharpe"] >= 0.3 for v in halves.values())
                              and r["money_full"]["ev_per_eval_discounted"] >= 150)
        res["rules"][rule] = r
        mf = r["money_full"]
        print(f"{rule:7s} trades {r['trades']}  net/day ${full['net_per_day']:.2f}  Sharpe {full['sharpe']:.2f} "
              f"(halves {halves['2010-2017']['sharpe']:.2f} / {halves['2018-2025']['sharpe']:.2f})  maxDD ${full['max_dd']:.0f}  "
              f"EV/eval ${mf['ev_per_eval_discounted']:.0f} (pass {mf['p_pass']:.0%}, size {mf['size']}, {mf['policy']}) "
              f"| 2018-25 ${r['money_2018_2025']['ev_per_eval_discounted']:.0f} | 2022 ${r['money_2022_only']['ev_per_eval_discounted']:.0f}"
              f"  -> {'CANDIDATE' if r['candidate'] else 'no'}")
    (OUT / "result.json").write_text(json.dumps(res, indent=2, default=str))
    verdict = "CANDIDATE: " + ", ".join(k for k, v in res["rules"].items() if v["candidate"]) \
        if any(v["candidate"] for v in res["rules"].values()) else "NO CANDIDATE"
    if not any(v.get("protocol_sha256") == h for v in ledger.read(ledger.VERDICTS)):
        ledger.append(ledger.VERDICTS, [{"family": "day_hold@v1", "stage": "exploration", "verdict": verdict,
                                         "protocol_sha256": h,
                                         "reasons": [f"{k}: Sharpe {v['full']['sharpe']:.2f}, EV/eval "
                                                     f"${v['money_full']['ev_per_eval_discounted']:.0f}"
                                                     for k, v in res["rules"].items()]}])
    print("OVERALL:", verdict)


if __name__ == "__main__":
    main()

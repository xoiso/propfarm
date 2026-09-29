"""Overnight-hold study (exploration; protocol results/studies/overnight_hold/protocol.md, frozen in the ledger)."""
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
from propfarm.strategies.common import Days, frame  # noqa: E402
from propfarm.strategies.rebalance import nyse_open  # noqa: E402

OUT = ROOT / "results" / "studies" / "overnight_hold"
PROTOCOL = OUT / "protocol.md"
FAM = "overnight_hold@v1"
MARKETS = {"NQ": "MNQX", "ES": "ESX", "RTY": "RTYX"}
WIN = {"ON": ("18:00", "09:25"), "ID": ("09:30", None), "DAY": ("18:00", None)}


def freeze_or_check() -> str:
    h = sha(text_bytes(PROTOCOL))
    recs = [r for r in ledger.read(ledger.TRIALS) if r.get("family") == FAM]
    if not recs:
        ledger.append(ledger.TRIALS, [{"family": FAM, "stage": "exploration", "protocol_sha256": h,
                                       "script_sha256": sha(text_bytes(Path(__file__))), "code_hash": code_hash()}])
    elif recs[0]["protocol_sha256"] != h:
        raise SystemExit("protocol changed after freezing - refusing")
    if any(v.get("family") == FAM for v in ledger.read(ledger.VERDICTS)):
        raise SystemExit("already run once")
    return h


def sigs(days: Days, rule: str) -> pd.DataFrame:
    a, b = WIN[rule]
    D = pd.DatetimeIndex(days.days)
    ok = nyse_open(D) & (days.pos(a) >= 0)
    t_in = days.ts(a)
    t_out = days.ts(b) if b else None
    return frame([{"time": t_in[i], "direction": 1, "entry": "market", "stop": -1e9, "target": 1e9,
                   "exit_time": t_out[i] if t_out is not None else pd.NaT}
                  for i in np.flatnonzero(ok) if not pd.isna(t_in[i]) and (t_out is None or not pd.isna(t_out[i]))])


def sharpe(x: pd.Series) -> float:
    sd = x.std(ddof=1)
    return float(x.mean() / sd * np.sqrt(252)) if len(x) > 1 and sd > 0 else float("nan")


def stats(pnl: pd.Series, pct: pd.Series) -> dict:
    eq = pnl.cumsum()
    return {"days": int(len(pnl)), "net_per_day": float(pnl.mean()), "sharpe_usd": sharpe(pnl),
            "sharpe_pct": sharpe(pct), "max_dd": float((eq.cummax().clip(lower=0) - eq).max()), "total": float(pnl.sum())}


def money(dt: pd.DataFrame, n: int = 20000) -> dict:
    best = None
    for size in (1, 2, 3):
        for pol in ("asap", "cap"):
            r = E.funnel(n=n, seed=11, sampler=E.bootstrap_days(dt, size), payout_at=pol)
            r.update(size=size, policy=pol)
            if best is None or r["ev_per_eval"] > best["ev_per_eval"]:
                best = r
    return {k: best[k] for k in ("size", "policy", "p_pass", "ev_per_eval", "ev_per_eval_discounted",
                                 "payout_to_trader_if_funded", "p_any_payout_if_funded", "days_per_attempt")}


def main() -> None:
    h = freeze_or_check()
    res = {"protocol_sha256": h, "code_hash": code_hash(), "markets": {}}
    for mk, sym in MARKETS.items():
        m1, d1 = load_research(sym)
        days = Days(m1, d1)
        em, mkt = ExecutionModel.load(sym), Market(m1, ExecConfig(qty=1, flat_et="16:44"))
        D = pd.DatetimeIndex(days.days)
        real = pd.Series((d1["close"] - (d1["adj"] if "adj" in d1 else 0.0)).to_numpy(),
                         index=pd.DatetimeIndex(d1.index.tz_localize(None) if d1.index.tz is not None else d1.index))
        pv = em.point_value
        out = {"data_hash_m1": data_hash(m1)}
        for rule in WIN:
            t = simulate_fast(mkt, sigs(days, rule), em)
            sess = pd.DatetimeIndex(trading_day(pd.DatetimeIndex(t["entry_time"])))
            dt = day_table(t, pd.Index(sorted(set(sess))))
            pnl = dt["pnl"]
            idx = pd.DatetimeIndex(dt.index)
            ref = real.reindex(idx - pd.Timedelta(days=1), method="ffill").to_numpy()   # prior close, real price
            pct = pd.Series(pnl.to_numpy() / (ref * pv), index=idx)
            costs = t.groupby(sess)["costs"].sum().reindex(idx).fillna(0.0).to_numpy()
            r = {"trades": int(len(t)), "full": stats(pnl, pct),
                 "stress_x1.5": stats(pnl - 0.5 * costs, pd.Series((pnl.to_numpy() - 0.5 * costs) / (ref * pv), index=idx)),
                 "halves": {k: stats(pnl[m], pct[m]) for k, m in (("2010-2017", idx < "2018-01-01"),
                                                                  ("2018-2025", idx >= "2018-01-01")) if m.any()},
                 "by_year": {int(y): stats(pnl[idx.year == y], pct[idx.year == y]) for y in sorted(set(idx.year))}}
            if rule == "ON":
                r["money_2018_2025"] = money(dt[idx >= "2018-01-01"])
                r["money_2022"] = money(dt[(idx >= "2022-01-01") & (idx < "2023-01-01")])
            out[rule] = r
            f = r["full"]
            print(f"{mk} {rule:3s} trades {r['trades']:5d} net/day ${f['net_per_day']:7.2f} Sharpe% {f['sharpe_pct']:.2f} "
                  f"Sharpe$ {f['sharpe_usd']:.2f} halves% " + " / ".join(f"{v['sharpe_pct']:.2f}" for v in r["halves"].values())
                  + (f" | EV list ${r['money_2018_2025']['ev_per_eval']:.0f} (disc ${r['money_2018_2025']['ev_per_eval_discounted']:.0f},"
                     f" size {r['money_2018_2025']['size']}, pass {r['money_2018_2025']['p_pass']:.0%}) 2022 list "
                     f"${r['money_2022']['ev_per_eval']:.0f}" if rule == "ON" else ""), flush=True)
        res["markets"][mk] = out
    nq = res["markets"]["NQ"]
    cand = bool(nq["ON"]["full"]["sharpe_pct"] >= 0.5
                and all(v["sharpe_pct"] >= 0.3 for v in nq["ON"]["halves"].values())
                and res["markets"]["ES"]["ON"]["full"]["total"] > 0 and res["markets"]["RTY"]["ON"]["full"]["total"] > 0
                and nq["ON"]["full"]["sharpe_pct"] > nq["DAY"]["full"]["sharpe_pct"]
                and max(res["markets"][m]["ON"]["money_2018_2025"]["ev_per_eval"] for m in ("NQ", "ES")) >= 150)
    res["verdict"] = "DRIFT-HARVEST CANDIDATE (owner decision)" if cand else "NO CANDIDATE - closed"
    (OUT / "result.json").write_text(json.dumps(res, indent=1, default=str))
    ledger.append(ledger.VERDICTS, [{"family": FAM, "stage": "exploration", "verdict": res["verdict"],
                                     "protocol_sha256": h}])
    print("OVERALL:", res["verdict"])


if __name__ == "__main__":
    main()

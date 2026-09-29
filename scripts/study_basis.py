"""Futures basis = leverage demand (basis@v1). Runs exactly results/studies/basis/protocol.md (refuses if it changed).
Needs data/ext/basis_daily.csv + basis_dividends.csv from scripts/fetch_basis_inputs.py (run on the owner's PC).

    python scripts/study_basis.py      -> results/studies/basis/result.json
"""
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

import gamma_audit as GA  # noqa: E402  (price_at, nw_t, ols)
import gamma_risk as GR  # noqa: E402  (block bootstrap money)
from propfarm.data.sessions import trading_day  # noqa: E402
from propfarm.engine.backtest import ExecConfig  # noqa: E402
from propfarm.engine.fast import Market, simulate_fast  # noqa: E402
from propfarm.farm.simulator import day_table  # noqa: E402
from propfarm.lab import ledger  # noqa: E402
from propfarm.lab.data import load_research  # noqa: E402
from propfarm.lab.execution import ExecutionModel  # noqa: E402
from propfarm.lab.provenance import code_hash, sha, text_bytes  # noqa: E402
from propfarm.strategies.common import Days, asof_before, frame  # noqa: E402
from propfarm.strategies.rebalance import nyse_open  # noqa: E402

OUT = ROOT / "results" / "studies" / "basis"
PROTOCOL = OUT / "protocol.md"
EXT = ROOT / "data" / "ext"
FAM = "basis@v1"
VAULT = pd.Timestamp("2025-09-01")
HALF = pd.Timestamp("2018-01-01")
MARKETS = {"ES": {"sym": "ESX", "idx": "gspc", "etf": "SPY", "ref": 6600.0},
           "NQ": {"sym": "MNQX", "idx": "ndx", "etf": "QQQ", "ref": 30590.0}}
MONTHS = {"H": 3, "M": 6, "U": 9, "Z": 12}


def frozen_hash() -> str:
    recs = [r for r in ledger.read(ledger.TRIALS) if r.get("family") == FAM]
    h = sha(text_bytes(PROTOCOL))
    if not recs or h != recs[0]["protocol_sha256"]:
        raise SystemExit("protocol.md missing from the ledger or changed after it was frozen - refusing to run")
    return h


def expiry(code: str, on: pd.Timestamp) -> pd.Timestamp:
    """Third Friday of the contract month; the year digit(s) are resolved to the decade nearest the bar's date."""
    i = len(code) - 1
    while code[i - 1].isdigit():
        i -= 1
    m, digits = MONTHS[code[i - 1]], code[i:]
    y = int(digits) + (2000 if len(digits) == 2 else on.year - on.year % 10)
    if y < on.year - 1:
        y += 10
    elif y > on.year + 2:
        y -= 10
    first = pd.Timestamp(year=y, month=m, day=1)
    return first + pd.Timedelta(days=(4 - first.dayofweek) % 7 + 14)


def basis(mk: str, spec: dict, daily: pd.DataFrame, divs: pd.DataFrame) -> pd.DataFrame:
    m1, d1 = load_research(spec["sym"])
    days = Days(m1, d1)
    D = pd.DatetimeIndex(days.days).normalize()
    c16, a16 = GA.price_at(days, "16:00")
    p = days.pos("16:00") - 1
    code = m1["contract"].to_numpy()[np.clip(p, 0, None)]
    df = pd.DataFrame({"F": c16 - a16, "C": c16, "A": a16, "code": code}, index=D)
    df = df[nyse_open(D) & np.isfinite(df["F"].to_numpy()) & (D < VAULT)]
    df["S"] = daily[spec["idx"]].reindex(df.index)
    df["r"] = daily["irx"].reindex(df.index) / 100.0
    etf = daily[spec["etf"].lower()].reindex(df.index)
    dv = divs[divs["ticker"] == spec["etf"]].set_index("date")["amount"].sort_index()
    cum = dv.cumsum()
    tot = lambda d: (cum[cum.index <= d].iloc[-1] if (cum.index <= d).any() else 0.0) - \
        (cum[cum.index <= d - pd.Timedelta(days=365)].iloc[-1] if (cum.index <= d - pd.Timedelta(days=365)).any() else 0.0)
    df["q"] = [tot(d) for d in df.index] / etf
    df["T"] = [(expiry(c, d) - d).days / 365.0 for c, d in zip(df["code"], df.index)]
    df["b"] = np.log(df["F"] / df["S"]) / df["T"] + df["q"] - df["r"]
    u = df[(df["T"] >= 20 / 365) & df["b"].notna() & np.isfinite(df["b"])]["b"]
    m20 = u.rolling(20, min_periods=20).mean()
    ref = u.rolling(252, min_periods=126)
    df["z"] = ((m20 - ref.mean()) / ref.std()).reindex(df.index).ffill(limit=15)   # carry z across roll gaps (< 3 wks)
    # real-price log returns 16:00 -> 16:00 without roll gaps (difference back-adjusted series)
    lr = np.log1p(df["C"].diff() / (df["C"].shift(1) - df["A"].shift(1)))
    df["fwd20"] = lr[::-1].rolling(20, min_periods=20).sum()[::-1].shift(-1)
    return df


def carrier(spec: dict) -> pd.DataFrame:
    """Long 1 micro 18:00 -> 16:44 every Lucid day; gross re-scaled to today's price, costs not scaled."""
    m1, d1 = load_research(spec["sym"])
    days = Days(m1, d1)
    all_days = pd.Index(sorted(set(trading_day(m1.index))))[1:-1]
    t18 = days.ts("18:00")
    rows = [{"time": t18[i], "direction": 1, "entry": "market", "stop": -1e9, "target": 1e9}
            for i in range(len(t18)) if not pd.isna(t18[i])]
    t = simulate_fast(Market(m1, ExecConfig(qty=1, flat_et="16:44")), frame(rows), ExecutionModel.load(spec["sym"]))
    dt = day_table(t, all_days)
    dt.index = pd.DatetimeIndex(dt.index).normalize()
    adj = m1["adj"].to_numpy(float)
    t["day"] = pd.DatetimeIndex(trading_day(pd.DatetimeIndex(t["exit_time"]))).normalize()
    t["real"] = t["entry_price"].to_numpy(float) - adj[m1.index.get_indexer(pd.DatetimeIndex(t["entry_time"]))]
    cost = t.groupby("day")["costs"].sum().reindex(dt.index).fillna(0)
    sc = (spec["ref"] / t.groupby("day")["real"].first().reindex(dt.index)).fillna(0)
    pnl = (dt["pnl"] + cost) * sc - cost
    low = np.minimum((dt["low"] + cost) * sc - cost, np.minimum(pnl, 0))
    return pd.DataFrame({"pnl": pnl, "low": low})


def main() -> None:
    h = frozen_hash()
    daily = pd.read_csv(EXT / "basis_daily.csv", parse_dates=["date"]).set_index("date")
    daily.index = pd.DatetimeIndex(daily.index).normalize()
    divs = pd.read_csv(EXT / "basis_dividends.csv", parse_dates=["date"])
    res = {"protocol_sha256": h, "code_hash": code_hash(), "script_sha256": sha(text_bytes(Path(__file__)))[:16],
           "inputs_sha256": {f: sha((EXT / f).read_bytes())[:16] for f in ("basis_daily.csv", "basis_dividends.csv")},
           "markets": {}}
    for mk, spec in MARKETS.items():
        df = basis(mk, spec, daily, divs)
        d = df.dropna(subset=["z", "fwd20"])
        X = np.column_stack([np.ones(len(d)), d["z"].to_numpy()])
        b = np.linalg.lstsq(X, d["fwd20"].to_numpy(), rcond=None)[0]
        e = d["fwd20"].to_numpy() - X @ b
        # Newey-West (20 lags) t of the slope
        n = len(d)
        XtX_inv = np.linalg.inv(X.T @ X)
        u = X * e[:, None]
        S = u.T @ u
        for L in range(1, 21):
            w = 1 - L / 21
            G = u[L:].T @ u[:-L]
            S += w * (G + G.T)
        V = XtX_inv @ S @ XtX_inv
        t_slope = float(b[1] / np.sqrt(V[1, 1]))
        cz = carrier(spec)
        zlag = asof_before(df["z"].dropna(), cz.index).to_numpy()
        cz = cz[np.isfinite(zlag)]
        zlag = zlag[np.isfinite(zlag)]
        rule = cz.copy()
        rule.loc[zlag > 0, ["pnl", "low"]] = 0.0
        money = {}
        for name, x in (("always_long", cz), ("basis_rule", rule)):
            money[name] = {"full": GR.money(x, True)["ev_per_eval"],
                           "half1": GR.money(x[x.index < HALF], True)["ev_per_eval"],
                           "half2": GR.money(x[x.index >= HALF], True)["ev_per_eval"]}
        usable = df[df["T"] >= 20 / 365]["b"]
        res["markets"][mk] = {"days_with_z": int(len(d)), "first": str(d.index[0].date()), "last": str(d.index[-1].date()),
                              "b_mean_bp": float(usable.mean() * 1e4), "b_sd_bp": float(usable.std() * 1e4),
                              "slope": float(b[1]), "nw_t": t_slope, "share_z_pos": float((zlag > 0).mean()),
                              "money": money}
        print(mk, json.dumps(res["markets"][mk]), flush=True)
    es, nq = res["markets"]["ES"], res["markets"]["NQ"]
    m = nq["money"]
    gain = {k: m["basis_rule"][k] - m["always_long"][k] for k in ("full", "half1", "half2")}
    ok = (es["slope"] < 0 and es["nw_t"] <= -2.0 and nq["slope"] < 0 and gain["full"] >= 50
          and gain["half1"] >= 0 and gain["half2"] >= 0)
    res["nq_money_gain"] = gain
    res["verdict"] = "SUPPORTED" if ok else "REJECTED"
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "result.json").write_text(json.dumps(res, indent=2, default=str))
    if not any(v.get("protocol_sha256") == h for v in ledger.read(ledger.VERDICTS)):
        ledger.append(ledger.VERDICTS, [{"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "family": FAM,
                                         "stage": "exploration", "protocol_sha256": h, "verdict": res["verdict"]}])
    print("VERDICT:", res["verdict"])


if __name__ == "__main__":
    main()

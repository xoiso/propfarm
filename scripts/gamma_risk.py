"""gamma_risk@v1 (results/studies/gamma_risk/protocol.md, frozen 2026-09-29 before running).

G2b: is SqueezeMetrics GEX's volatility information replicable from simpler FREE variables (returns, drawdown,
     VIX term structure)?  Same expanding OLS + Clark-West as the gamma audit.
G3:  does a pre-open volatility forecast tell the Lucid drift-bet carrier (long 1 MNQ, 18:00 -> 16:44) when NOT to
     trade?  R0 always long, R1 skip top-fifth BASE forecast days, R2 skip top-fifth FULL (with GEX) forecast days.
     Money: Lucid funnel, stationary block bootstrap (mean block 20 days) primary, iid beside it.

    python scripts/gamma_risk.py        -> results/studies/gamma_risk/result.json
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

import gamma_audit as GA  # noqa: E402
from propfarm.data.sessions import trading_day  # noqa: E402
from propfarm.engine.backtest import ExecConfig  # noqa: E402
from propfarm.engine.fast import Market, simulate_fast  # noqa: E402
from propfarm.farm import economics as E  # noqa: E402
from propfarm.farm.simulator import day_table  # noqa: E402
from propfarm.lab import ledger  # noqa: E402
from propfarm.lab.data import load_ext, load_research  # noqa: E402
from propfarm.lab.execution import ExecutionModel  # noqa: E402
from propfarm.lab.provenance import code_hash, sha, text_bytes  # noqa: E402
from propfarm.strategies.common import Days, asof_before, frame  # noqa: E402
from propfarm.strategies.wide import _real_lr  # noqa: E402

OUT = ROOT / "results" / "studies" / "gamma_risk"
PROTOCOL = OUT / "protocol.md"
FAR = 1e9
EVAL_START, EVAL_END = pd.Timestamp("2014-01-01"), pd.Timestamp("2025-08-31")
FC_START = pd.Timestamp("2012-07-01")
GEX_AVAIL = pd.Timedelta(hours=29, minutes=30)        # value dated X published ~05:30 ET on X+1
SIMS, BLOCK = 20000, 20
BASE = ["har1", "har5", "har22", "log_vix"]
FULL = BASE + ["neg", "gex_rank"]


def frozen_hash() -> str:
    recs = [r for r in ledger.read(ledger.TRIALS) if r.get("family") == "gamma_risk@v1"]
    h = sha(text_bytes(PROTOCOL))
    if not recs or h != recs[0]["protocol_sha256"]:
        raise SystemExit("protocol.md missing from the ledger or changed after it was frozen - refusing to run")
    return h


def naive(s: pd.Series) -> pd.Series:
    s = s.dropna().sort_index().copy()
    s.index = pd.DatetimeIndex(s.index.tz_localize(None) if s.index.tz is not None else s.index).normalize()
    return s


# ------------------------------------------------------------------------------------------------ G2b
def nested_cw(d: pd.DataFrame, base: list, full: list) -> dict:
    d = d.dropna(subset=["log_rv"] + full)
    rows = []
    for M in pd.period_range(GA.OOS_START, GA.END, freq="M"):
        tr = d[d.index < M.start_time]
        te = d[(d.index >= M.start_time) & (d.index <= M.end_time)]
        if not len(te):
            continue
        fc = {}
        for name, cols in (("base", base), ("full", full)):
            X = np.column_stack([np.ones(len(tr)), tr[cols].to_numpy()])
            b = np.linalg.lstsq(X, tr.log_rv.to_numpy(), rcond=None)[0]
            fc[name] = np.column_stack([np.ones(len(te)), te[cols].to_numpy()]) @ b
        rows.append(pd.DataFrame({"y": te.log_rv, "f_base": fc["base"], "f_full": fc["full"]}, index=te.index))
    fo = pd.concat(rows)
    e1, e2 = fo.y - fo.f_base, fo.y - fo.f_full
    cw = (e1 ** 2 - (e2 ** 2 - (fo.f_base - fo.f_full) ** 2)).to_numpy()
    return {"n_oos": int(len(fo)), "oos_r2_gain": float(1 - (e2 ** 2).sum() / (e1 ** 2).sum()),
            "cw_t_nw5": GA.nw_t(cw, 5), "cw_t_plain": GA.plain_t(cw)}


def g2b(sym: str, gx, rank, vix, vix3m) -> dict:
    df = GA.build(sym, gx, rank, vix)
    _, d1 = load_research(sym)
    lr = _real_lr(d1)
    lr.index = pd.DatetimeIndex(lr.index.tz_localize(None) if lr.index.tz is not None else lr.index).normalize()
    L = lr.fillna(0).cumsum()
    days = pd.DatetimeIndex(df.index)
    df["r1"] = asof_before(lr, days).to_numpy()
    df["r5"] = asof_before(lr.rolling(5, min_periods=5).sum(), days).to_numpy()
    df["dd"] = asof_before(L - L.rolling(252, min_periods=252).max(), days).to_numpy()
    df["vix_ts"] = np.log(GA.known_before(vix, days, 7) / GA.known_before(vix3m, days, 7))
    base2 = BASE + ["r1", "r5", "dd", "vix_ts"]
    out = {"G2_replay": nested_cw(df, BASE, FULL),                     # same rows as G2b (sanity)
           "free_vars_vs_base": nested_cw(df, BASE, base2),
           "G2b": nested_cw(df, base2, base2 + ["neg", "gex_rank"])}
    return out


# ------------------------------------------------------------------------------------------------ G3
def forecasts(gx, rank, vix) -> tuple[pd.DataFrame, Days, pd.DataFrame]:
    """Per Lucid day D (18:00 entry the evening before): out-of-sample BASE / FULL forecasts of D's cash log RV,
    using only what is known at 18:00: HAR through D-1, VIX close before D, GEX published by the entry time."""
    df = GA.build("MNQX", gx, rank, vix)                              # full NYSE sessions: target + HAR
    m1, d1 = load_research("MNQX")
    days = Days(m1, d1)
    all_days = pd.DatetimeIndex(days.days).normalize()
    entry_local = pd.DatetimeIndex(days.ts("18:00")).tz_convert("America/New_York").tz_localize(None)
    pub = pd.DatetimeIndex(gx.index) + GEX_AVAIL

    def gex_known(series: pd.Series, when: pd.DatetimeIndex) -> np.ndarray:
        pos = pub.searchsorted(when, side="right") - 1                 # published at or before `when`
        ok = (pos >= 0) & ~pd.isna(when)
        v = np.where(ok, series.reindex(gx.index).to_numpy(float)[np.clip(pos, 0, None)], np.nan)
        age = (when - gx.index[np.clip(pos, 0, None)]).days.to_numpy()
        return np.where(ok & (age <= 8), v, np.nan)

    lr = df["log_rv"]
    feat = pd.DataFrame(index=all_days)
    feat["har1"] = asof_before(lr, all_days).to_numpy()
    feat["har5"] = asof_before(lr.rolling(5, min_periods=5).mean(), all_days).to_numpy()
    feat["har22"] = asof_before(lr.rolling(22, min_periods=22).mean(), all_days).to_numpy()
    feat["log_vix"] = np.log(GA.known_before(vix, all_days, 7))
    g = gex_known(gx, entry_local)
    feat["neg"] = np.where(np.isfinite(g), (g < 0).astype(float), np.nan)
    feat["gex_rank"] = gex_known(rank, entry_local)
    feat["log_rv"] = lr.reindex(all_days).to_numpy()                   # target only on full sessions
    for name, cols in (("f_base", BASE), ("f_full", FULL)):
        feat[name] = np.nan
    for M in pd.period_range(FC_START, EVAL_END, freq="M"):
        tr = feat[(feat.index < M.start_time)].dropna(subset=["log_rv"] + FULL)
        te_mask = (feat.index >= M.start_time) & (feat.index <= M.end_time)
        te = feat[te_mask]
        for name, cols in (("f_base", BASE), ("f_full", FULL)):
            X = np.column_stack([np.ones(len(tr)), tr[cols].to_numpy()])
            b = np.linalg.lstsq(X, tr.log_rv.to_numpy(), rcond=None)[0]
            feat.loc[te_mask, name] = np.column_stack([np.ones(len(te)), te[cols].to_numpy()]) @ b
    for name in ("f_base", "f_full"):
        feat[name.replace("f_", "rank_")] = GA.low_rank(feat[name], 252, 252)
    return feat, days, d1


def block_days(p: np.ndarray, lo: np.ndarray, size: float, L: int = BLOCK):
    """Stationary block bootstrap sampler (each attempt walks forward through history, jumping with prob 1/L)."""
    N = len(p)
    state: dict = {}

    def draw(rng, n):
        idx = state.get(n)
        if idx is None:
            idx = rng.integers(0, N, n)
        else:
            jump = rng.random(n) < 1.0 / L
            idx = np.where(jump, rng.integers(0, N, n), (idx + 1) % N)
        state[n] = idx
        return p[idx] * size, lo[idx] * size
    return draw


def money(dt: pd.DataFrame, block: bool) -> dict:
    p, lo = dt["pnl"].to_numpy(float), dt["low"].to_numpy(float)
    best = None
    for size in (1, 2, 3):
        for pol in ("asap", "cap"):
            smp = block_days(p, lo, size) if block else E.bootstrap_days(dt, size)
            r = E.funnel(n=SIMS, seed=11, sampler=smp, payout_at=pol)
            r.update(size=size, policy=pol)
            if best is None or r["ev_per_eval"] > best["ev_per_eval"]:
                best = r
    return {k: best[k] for k in ("size", "policy", "p_pass", "ev_per_eval", "ev_per_eval_discounted",
                                 "payout_to_trader_if_funded", "days_per_attempt")}


def stats(pnl: pd.Series) -> dict:
    eq = pnl.cumsum()
    sd = pnl.std(ddof=1)
    return {"days": int(len(pnl)), "traded_days": int((pnl != 0).sum()), "net_per_day": float(pnl.mean()),
            "sharpe": float(pnl.mean() / sd * np.sqrt(252)) if sd > 0 else float("nan"),
            "max_dd": float((eq.cummax().clip(lower=0) - eq).max()), "total": float(pnl.sum())}


def g3(gx, rank, vix) -> dict:
    feat, days, d1 = forecasts(gx, rank, vix)
    m1 = days.m1
    all_days = pd.Index(sorted(set(trading_day(m1.index))))[1:-1]
    c = d1["close"].copy()
    c.index = c.index.tz_localize(None) if c.index.tz is not None else c.index
    sig = asof_before(pd.Series(1.0, index=c.index), days.days).to_numpy()
    t18 = days.ts("18:00")
    rows = [{"time": t18[i], "direction": 1, "entry": "market", "stop": -FAR, "target": FAR}
            for i in range(len(sig)) if np.isfinite(sig[i]) and not pd.isna(t18[i])]
    em = ExecutionModel.load("MNQX")
    t = simulate_fast(Market(m1, ExecConfig(qty=1, flat_et="16:44")), frame(rows), em)
    dt = day_table(t, all_days)
    dt.index = pd.DatetimeIndex(dt.index).normalize()
    # re-scale to today's contract size: x (last pre-vault real price / that day's entry real price)
    adj = m1["adj"].to_numpy(float)
    p_ref = float(m1["close"].iloc[-1] - adj[-1])
    ent = t.copy()
    ent["day"] = pd.DatetimeIndex(trading_day(pd.DatetimeIndex(ent["exit_time"]))).normalize()
    epos = m1.index.get_indexer(pd.DatetimeIndex(ent["entry_time"]))
    ent["real_entry"] = ent["entry_price"].to_numpy(float) - adj[epos]
    scale = (p_ref / ent.groupby("day")["real_entry"].first()).reindex(dt.index)
    dt = dt[(dt.index >= EVAL_START) & (dt.index <= EVAL_END)]
    sc = scale.reindex(dt.index).fillna(0.0)
    raw = dt.copy()
    dt = dt.mul(sc, axis=0)
    f = feat.reindex(dt.index)
    below200 = asof_before((c < c.rolling(200, min_periods=200).mean()).astype(float), dt.index).to_numpy()

    rules = {"R0": np.zeros(len(dt), bool), "R1": (f["rank_base"] >= 0.8).to_numpy(),
             "R2": (f["rank_full"] >= 0.8).to_numpy()}
    out = {"p_ref": p_ref, "eval_days": int(len(dt)), "missing_forecast_days": int(f["rank_full"].isna().sum()),
           "rules": {}}
    idx = dt.index
    halves = {"2014-2019": idx < "2020-01-01", "2020-2025": idx >= "2020-01-01"}
    for name, skip in rules.items():
        d = dt.copy()
        d.loc[skip, ["pnl", "low"]] = 0.0
        r = {"skipped": int(skip.sum()), "full": stats(d["pnl"]),
             "halves": {h: stats(d.loc[m, "pnl"]) for h, m in halves.items()},
             "raw_dollars": stats(raw["pnl"].where(~skip, 0.0)),
             "money_block": money(d, True), "money_iid": money(d, False),
             "money_block_halves": {h: money(d[m], True) for h, m in halves.items()},
             "money_block_2022": money(d[(idx >= "2022-01-01") & (idx < "2023-01-01")], True)}
        if skip.any():
            kept, rem = dt.loc[~skip, "pnl"], dt.loc[skip, "pnl"]
            r["removed_by_year"] = {int(y): int(v) for y, v in pd.Series(skip, index=idx).groupby(idx.year).sum().items()}
            r["removed_days"] = {"mean": float(rem.mean()), "sd": float(rem.std()), "worst": float(rem.min()),
                                 "share_of_100_worst_days": float(np.isin(dt["pnl"].nsmallest(100).index, rem.index).mean())}
            r["kept_days"] = {"mean": float(kept.mean()), "sd": float(kept.std())}
            r["overlap_with_below_ma200"] = float(np.nanmean(below200[skip]))
        out["rules"][name] = r
        mb = r["money_block"]
        print(f"{name}: skipped {r['skipped']}  Sharpe {r['full']['sharpe']:.2f}  maxDD ${r['full']['max_dd']:.0f}  "
              f"EV/eval list block ${mb['ev_per_eval']:.0f} (pass {mb['p_pass']:.0%}, size {mb['size']}, {mb['policy']})"
              f"  iid ${r['money_iid']['ev_per_eval']:.0f}  halves "
              + " / ".join(f"${v['ev_per_eval']:.0f}" for v in r["money_block_halves"].values())
              + f"  2022 ${r['money_block_2022']['ev_per_eval']:.0f}", flush=True)
    ev = {k: v["money_block"]["ev_per_eval"] for k, v in out["rules"].items()}
    evh = {k: {h: v["money_block_halves"][h]["ev_per_eval"] for h in halves} for k, v in out["rules"].items()}
    out["decision"] = {
        "RISK_FILTER_WORKS": bool(ev["R1"] - ev["R0"] >= 50 and all(evh["R1"][h] >= evh["R0"][h] for h in halves)),
        "GEX_ADDS_MONEY": bool(ev["R2"] - ev["R1"] >= 25 and all(evh["R2"][h] >= evh["R1"][h] for h in halves))}
    return out


def main() -> None:
    h = frozen_hash()
    ext = load_ext(["GEX", "VIX", "VIX3M"])
    gx = naive(ext["GEX"]["close"])
    rank = GA.low_rank(gx)
    vix, vix3m = naive(ext["VIX"]["close"]), naive(ext["VIX3M"]["close"])
    res = {"protocol_sha256": h, "code_hash": code_hash(), "script_sha256": sha(text_bytes(Path(__file__)))[:16],
           "G2b": {}, "G3": None}
    for sym, spec in GA.MARKETS.items():
        res["G2b"][spec["label"]] = g2b(sym, gx, rank, vix, vix3m)
        print(spec["label"], json.dumps(res["G2b"][spec["label"]]), flush=True)
    res["G2b_decision"] = {"GEX_UNIQUE": any(v["G2b"]["cw_t_nw5"] >= 1.645 for v in res["G2b"].values())}
    res["G3"] = g3(gx, rank, vix)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "result.json").write_text(json.dumps(res, indent=2, default=str))
    verdict = {**res["G2b_decision"], **res["G3"]["decision"]}
    if not any(v.get("protocol_sha256") == h for v in ledger.read(ledger.VERDICTS)):
        ledger.append(ledger.VERDICTS, [{"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                         "family": "gamma_risk@v1", "stage": "mechanism-check+money",
                                         "protocol_sha256": h, "verdict": verdict}])
    print("DECISION:", verdict)


if __name__ == "__main__":
    main()

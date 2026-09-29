"""Recency rotation study (rotation@v1) - does trading the recently best strategies from a library work?
Runs exactly the frozen protocol results/studies/rotation/protocol.md (refuses if it changed).

    python scripts/study_rotation.py matrices   # build daily P&L per rule (cached in data/cache/, not committed)
    python scripts/study_rotation.py run        # rotation, nulls, verdict -> results/studies/rotation/result.json
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from propfarm.data.sessions import trading_day  # noqa: E402
from propfarm.engine.backtest import ExecConfig  # noqa: E402
from propfarm.engine.fast import Market, simulate_fast  # noqa: E402
from propfarm.lab import ledger  # noqa: E402
from propfarm.lab.data import load_research  # noqa: E402
from propfarm.lab.execution import ExecutionModel  # noqa: E402
from propfarm.lab.provenance import code_hash, sha, text_bytes  # noqa: E402
from propfarm.strategies import screen  # noqa: E402
from propfarm.strategies.common import Days  # noqa: E402
from propfarm.strategies.wide import _real_lr  # noqa: E402

OUT = ROOT / "results" / "studies" / "rotation"
PROTOCOL = OUT / "protocol.md"
CACHE = ROOT / "data" / "cache"
FAM = "rotation@v1"
MARKETS = {"NQ": "MNQX", "ES": "ESX"}
K, REPS, SEED = 5, 1000, 20260929
VARIANTS = {"V5": (5, False), "V20": (20, False), "V60": (60, False), "V20f": (20, True)}
FILTER_L = 126
HALF = pd.Timestamp("2018-01-01")
T_BAR, NULL_BAR = 2.50, 0.99


def frozen_hash() -> str:
    recs = [r for r in ledger.read(ledger.TRIALS) if r.get("family") == FAM]
    h = sha(text_bytes(PROTOCOL))
    if not recs or h != recs[0]["protocol_sha256"]:
        raise SystemExit("protocol.md missing from the ledger or changed after it was frozen - refusing to run")
    return h


def _rules(lib: str) -> list[dict]:
    p = ROOT / "results" / "studies" / ("screen500" if lib == "L1" else "screen1500") / "rules.json"
    r = json.loads(p.read_text())
    return r["rules"] if isinstance(r, dict) else r


# ------------------------------------------------------------------------------------------ matrices
def matrix_l1(sym: str) -> pd.DataFrame:
    import screen500 as S5
    m1, d1 = load_research(sym)
    days = Days(m1, d1)
    mkt, em = Market(m1, ExecConfig(qty=1, flat_et="16:44")), ExecutionModel.load(sym)
    tdays = pd.DatetimeIndex(sorted(set(trading_day(m1.index))))
    cols = {}
    t0 = time.time()
    for i, r in enumerate(_rules("L1")):
        s = screen.signals(days, d1, r)
        t = simulate_fast(mkt, s, em) if len(s) else pd.DataFrame(columns=["net_pnl", "exit_time"])
        t = S5._limit_as_market(t, em)
        cols[r["id"]] = S5._daily(t, tdays).to_numpy(float)
        if (i + 1) % 100 == 0:
            print(f"  L1 {sym}: {i + 1}/500 ({time.time() - t0:.0f}s)", flush=True)
    return pd.DataFrame(cols, index=pd.DatetimeIndex(tdays).tz_localize(None) if tdays.tz is not None else tdays)


def matrices_l2() -> dict:
    import screen1500 as S15
    env = S15._env()
    out = {}
    for mk in MARKETS:
        e = env[mk]
        D = e["D"]
        cols = {}
        for r in _rules("L2"):
            pos, _, net = S15._rule_pnl(e, r, "1900-01-01", "2100-01-01")
            v = np.zeros(len(D))
            v[pos] = net
            cols[r["id"]] = v
        idx = pd.DatetimeIndex(D)
        out[mk] = pd.DataFrame(cols, index=idx.tz_localize(None) if idx.tz is not None else idx)
    return out


def build() -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    for mk, sym in MARKETS.items():
        f = CACHE / f"rotation_L1_{mk}.parquet"
        if not f.exists():
            m = matrix_l1(sym)
            m.columns = m.columns.astype(str)
            m.to_parquet(f)
    if not all((CACHE / f"rotation_L2_{mk}.parquet").exists() for mk in MARKETS):
        for mk, m in matrices_l2().items():
            m.columns = m.columns.astype(str)
            m.to_parquet(CACHE / f"rotation_L2_{mk}.parquet")
    print("matrices cached")


def load(lib: str, mk: str) -> pd.DataFrame:
    m = pd.read_parquet(CACHE / f"rotation_{lib}_{mk}.parquet")
    m.columns = m.columns.astype(int)
    m.index = pd.DatetimeIndex(m.index).normalize()
    return m[m.index < "2025-09-01"]


# ------------------------------------------------------------------------------------------ rotation
def tstat(x: np.ndarray) -> float:
    x = np.asarray(x, float)
    sd = x.std(ddof=1)
    return float(np.sqrt(len(x)) * x.mean() / sd) if len(x) > 1 and sd > 0 else float("nan")


def weeks(idx: pd.DatetimeIndex) -> list[np.ndarray]:
    iso = idx.isocalendar()
    key = (iso["year"].to_numpy() * 100 + iso["week"].to_numpy())
    out, start = [], 0
    for i in range(1, len(key) + 1):
        if i == len(key) or key[i] != key[start]:
            out.append(np.arange(start, i))
            start = i
    return out


def rotate(M: pd.DataFrame, L: int, filt: bool, rng: np.random.Generator) -> dict:
    P = M.to_numpy(float)
    ids = M.columns.to_numpy()
    cs = np.vstack([np.zeros(P.shape[1]), np.cumsum(P, axis=0)])        # cs[i] = sum of rows < i
    wk = [w for w in weeks(M.index) if w[0] >= FILTER_L]                 # common start for all variants
    port, bottom, dates = [], [], []
    ics, null_tot = [], np.zeros(REPS)
    picks = []
    for w in wk:
        i0 = w[0]
        score = cs[i0] - cs[i0 - L]
        univ = np.arange(P.shape[1])
        if filt:
            univ = univ[(cs[i0] - cs[i0 - FILTER_L])[univ] > 0]
        nxt = P[w].sum(axis=0)
        if len(univ):
            order = univ[np.lexsort((ids[univ], -score[univ]))]
            top, bot = order[:K], order[::-1][:K]
            port.append(P[np.ix_(w, top)].mean(axis=1))
            bottom.append(P[np.ix_(w, bot)].mean(axis=1))
            picks.append(top)
            k = min(K, len(univ))
            r = np.argpartition(rng.random((REPS, len(univ))), k - 1, axis=1)[:, :k] if len(univ) > k else np.tile(np.arange(len(univ)), (REPS, 1))
            null_tot += nxt[univ][r].mean(axis=1)
        else:
            port.append(np.zeros(len(w)))
            bottom.append(np.zeros(len(w)))
            picks.append(np.array([], int))
        dates.append(M.index[w])
        if nxt.std() > 0 and score.std() > 0:
            ics.append(spearmanr(score, nxt).statistic)
    daily = pd.Series(np.concatenate(port), index=np.concatenate(dates))
    bot = pd.Series(np.concatenate(bottom), index=daily.index)
    total = float(daily.sum())
    ics = np.asarray(ics, float)
    h1, h2 = daily[daily.index < HALF], daily[daily.index >= HALF]
    return {"daily": daily, "picks": picks,
            "res": {"sessions": int(len(daily)), "weeks": len(wk), "first": str(daily.index[0].date()),
                    "net": total, "per_day": float(daily.mean()), "t": tstat(daily.to_numpy()),
                    "half1": {"net": float(h1.sum()), "t": tstat(h1.to_numpy())},
                    "half2": {"net": float(h2.sum()), "t": tstat(h2.to_numpy())},
                    "null_pct": float((null_tot < total).mean()), "null_mean": float(null_tot.mean()),
                    "bottom5": {"net": float(bot.sum()), "t": tstat(bot.to_numpy())},
                    "ic_mean": float(np.nanmean(ics)), "ic_t": tstat(ics[np.isfinite(ics)]),
                    "library_mean_per_day": float(P[FILTER_L:].mean())}}


def run() -> None:
    h = frozen_hash()
    rules = {lib: {r["id"]: r for r in _rules(lib)} for lib in ("L1", "L2")}
    res = {"protocol_sha256": h, "code_hash": code_hash(), "script_sha256": sha(text_bytes(Path(__file__)))[:16],
           "results": {}}
    for lib in ("L1", "L2"):
        for mk, sym in MARKETS.items():
            M = load(lib, mk)
            _, d1 = load_research(sym)
            lr = _real_lr(d1)
            lr.index = pd.DatetimeIndex(lr.index.tz_localize(None) if lr.index.tz is not None else lr.index).normalize()
            for v, (L, filt) in VARIANTS.items():
                out = rotate(M, L, filt, np.random.default_rng(SEED))
                r = out["res"]
                mret = lr.reindex(out["daily"].index)
                r["corr_with_market_return"] = float(out["daily"].corr(mret))
                if lib == "L1":
                    kinds = pd.Series([f"{rules[lib][int(M.columns[j])]['kind']}/{rules[lib][int(M.columns[j])].get('mode', '-')}"
                                       for p in out["picks"] for j in p])
                else:
                    kinds = pd.Series([rules[lib][int(M.columns[j])]["dir"] for p in out["picks"] for j in p])
                r["picked_types_top"] = kinds.value_counts(normalize=True).head(6).round(3).to_dict()
                res["results"][f"{lib}/{mk}/{v}"] = r
                print(f"{lib} {mk} {v:5s} net ${r['net']:9.0f}  ${r['per_day']:6.2f}/day  t {r['t']:5.2f}  halves "
                      f"{r['half1']['t']:5.2f}/{r['half2']['t']:5.2f}  null {r['null_pct']:.1%}  IC {r['ic_mean']:+.3f} "
                      f"(t {r['ic_t']:5.2f})  bottom5 t {r['bottom5']['t']:5.2f}  corr mkt {r['corr_with_market_return']:+.2f}",
                      flush=True)
    edge = []
    for lib in ("L1", "L2"):
        for v in VARIANTS:
            nq, es = res["results"][f"{lib}/NQ/{v}"], res["results"][f"{lib}/ES/{v}"]
            if (nq["t"] >= T_BAR and nq["null_pct"] >= NULL_BAR and nq["half1"]["net"] > 0 and nq["half2"]["net"] > 0
                    and es["net"] > 0):
                edge.append(f"{lib}/{v}")
    res["verdict"] = f"EDGE: {edge}" if edge else "NO EDGE"
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "result.json").write_text(json.dumps(res, indent=2, default=str))
    if not any(v.get("protocol_sha256") == h for v in ledger.read(ledger.VERDICTS)):
        ledger.append(ledger.VERDICTS, [{"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "family": FAM,
                                         "stage": "exploration", "protocol_sha256": h, "verdict": res["verdict"]}])
    print("VERDICT:", res["verdict"])


if __name__ == "__main__":
    {"matrices": build, "run": run}[sys.argv[1]]()

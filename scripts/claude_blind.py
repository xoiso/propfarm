"""Blind historical test of Claude as a discretionary trader (claude_blind@v1; protocol results/studies/claude_blind/
protocol.md). `make` builds 400 blinded episodes in 20 batches (texts + a private key kept OUT of the repo until
grading); agents return calls; `grade` scores them.

    python scripts/claude_blind.py make  <private_dir>
    python scripts/claude_blind.py grade <private_dir>     (reads <private_dir>/decisions/batch_XX.json)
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

from propfarm.data.sessions import ET, trading_day  # noqa: E402
from propfarm.engine.backtest import ExecConfig  # noqa: E402
from propfarm.engine.fast import Market, simulate_fast  # noqa: E402
from propfarm.lab import ledger  # noqa: E402
from propfarm.lab.data import load_ext, load_research  # noqa: E402
from propfarm.lab.execution import ExecutionModel  # noqa: E402
from propfarm.lab.provenance import sha, text_bytes  # noqa: E402
from propfarm.strategies.common import Days, frame  # noqa: E402
from propfarm.strategies.rebalance import nyse_open  # noqa: E402

OUT = ROOT / "results" / "studies" / "claude_blind"
PROTOCOL = OUT / "protocol.md"
FAM = "claude_blind@v1"
MARKETS = {"NQ": ("MNQX", 2.0), "ES": ("ESX", 5.0)}
N_PER, BATCH, SEED = 200, 20, 20260930
LO, HI = pd.Timestamp("2011-01-01"), pd.Timestamp("2025-08-29")
WEEKDAY = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def frozen_hash() -> str:
    recs = [r for r in ledger.read(ledger.TRIALS) if r.get("family") == FAM]
    h = sha(text_bytes(PROTOCOL))
    if not recs or h != recs[0]["protocol_sha256"]:
        raise SystemExit("protocol.md missing from the ledger or changed after it was frozen - refusing to run")
    return h


def naive_days(idx) -> pd.DatetimeIndex:
    i = pd.DatetimeIndex(idx)
    return (i.tz_localize(None) if i.tz is not None else i).normalize()


def carrier(sym: str, pv: float) -> pd.DataFrame:
    """Always-long 1 micro 18:00 -> 16:44 per Lucid session: net returns long / short as a fraction of entry."""
    m1, d1 = load_research(sym)
    days = Days(m1, d1)
    t18 = days.ts("18:00")
    rows = [{"time": t18[i], "direction": 1, "entry": "market", "stop": -1e9, "target": 1e9}
            for i in range(len(t18)) if not pd.isna(t18[i])]
    t = simulate_fast(Market(m1, ExecConfig(qty=1, flat_et="16:44")), frame(rows), ExecutionModel.load(sym))
    adj = m1["adj"].to_numpy(float)
    real = t["entry_price"].to_numpy(float) - adj[m1.index.get_indexer(pd.DatetimeIndex(t["entry_time"]))]
    den = real * pv
    out = pd.DataFrame({"long": (t["gross_pnl"] - t["costs"]).to_numpy() / den,
                        "short": (-t["gross_pnl"] - t["costs"]).to_numpy() / den},
                       index=naive_days(trading_day(pd.DatetimeIndex(t["exit_time"]))))
    return out[~out.index.duplicated(keep="first")]


def episode_text(k: int, S: pd.Timestamp, m1: pd.DataFrame, d1: pd.DataFrame, vix: pd.Series, td: np.ndarray) -> str:
    dd = d1.copy()
    dd.index = naive_days(dd.index)
    prev = dd[dd.index < S].iloc[-60:]
    base = float(prev["close"].iloc[-1] - prev["adj"].iloc[-1])
    f = lambda x: f"{100 * x / base:.2f}"
    vol = prev["volume"] / prev["volume"].mean()
    lines = [f"EPISODE {k} - upcoming session: {WEEKDAY[S.dayofweek]}",
             "Daily bars, oldest first (d-59 .. d0 = last completed session); O H L C as % of the last close; v = volume vs 60-day average"]
    for j, (_, r) in enumerate(prev.iterrows()):
        a = r["adj"]
        lines.append(f"d-{59 - j:02d} O {f(r['open'] - a)} H {f(r['high'] - a)} L {f(r['low'] - a)} C {f(r['close'] - a)} v {vol.iloc[j]:.2f}")
    last = prev.index[-1]
    lo, hi = np.searchsorted(td, np.datetime64(last), "left"), np.searchsorted(td, np.datetime64(last), "right")
    b = m1.iloc[lo:hi]
    loc = b.index.tz_convert(ET)
    mins = loc.hour * 60 + loc.minute
    real = b[["open", "high", "low", "close"]].sub(b["adj"], axis=0)

    def bar(mask, label):
        x = real[mask]
        if not len(x):
            return f"{label}: no trading"
        return f"{label}: O {f(x['open'].iloc[0])} H {f(x['high'].max())} L {f(x['low'].min())} C {f(x['close'].iloc[-1])}"
    even = (mins >= 18 * 60) | (mins < 9 * 60 + 30)
    lines.append("Last session intraday (US Eastern time), same scale:")
    lines.append(bar(np.asarray(even), "overnight 18:00-09:30"))
    for s in range(9 * 60 + 30, 16 * 60, 30):
        lines.append(bar(np.asarray((mins >= s) & (mins < s + 30)), f"{s // 60:02d}:{s % 60:02d}"))
    lines.append(bar(np.asarray((mins >= 16 * 60) & (mins < 17 * 60)), "16:00-17:00"))
    v = vix[vix.index < S]
    rank = float((v.iloc[-253:-1] < v.iloc[-1]).mean()) if len(v) > 253 else float("nan")
    lines.append(f"VIX: last close ranks {rank:.2f} within its previous year (0 = lowest, 1 = highest); "
                 f"1-day change {100 * (v.iloc[-1] / v.iloc[-2] - 1):+.1f}%; 5-day change {100 * (v.iloc[-1] / v.iloc[-6] - 1):+.1f}%")
    return "\n".join(lines)


def make(priv: Path) -> None:
    frozen_hash()
    priv.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)
    vix = load_ext(["VIX"])["VIX"]["close"]
    vix.index = naive_days(vix.index)
    eps = []
    for mk, (sym, pv) in MARKETS.items():
        m1, d1 = load_research(sym)
        car = carrier(sym, pv)
        dd = naive_days(d1.index)
        td = naive_days(trading_day(m1.index)).values.astype("datetime64[ns]")
        cand = car.index[(car.index >= LO) & (car.index <= HI)]
        cand = cand[nyse_open(cand)]
        ok = [S for S in cand if dd.searchsorted(S) >= 61]
        pick = sorted(rng.choice(len(ok), N_PER, replace=False))
        for i in pick:
            eps.append({"market": mk, "session": ok[i], "m1": m1, "d1": d1, "td": td})
    order = rng.permutation(len(eps))
    key, texts = [], []
    for k, j in enumerate(order, start=1):
        e = eps[j]
        texts.append(episode_text(k, e["session"], e["m1"], e["d1"], vix, e["td"]))
        key.append({"id": k, "market": e["market"], "session": str(e["session"].date())})
    (priv / "key.json").write_text(json.dumps(key))
    for b in range(len(texts) // BATCH):
        (priv / f"batch_{b + 1:02d}.txt").write_text("\n\n".join(texts[b * BATCH:(b + 1) * BATCH]))
    print(f"{len(texts)} episodes in {len(texts) // BATCH} batches -> {priv}")


def _t(x: np.ndarray) -> float:
    return float(np.sqrt(len(x)) * x.mean() / x.std(ddof=1)) if len(x) > 1 and x.std(ddof=1) > 0 else float("nan")


def grade(priv: Path) -> None:
    h = frozen_hash()
    key = pd.DataFrame(json.loads((priv / "key.json").read_text())).set_index("id")
    dec = []
    for p in sorted((priv / "decisions").glob("batch_*.json")):
        dec += json.loads(p.read_text())
    d = pd.DataFrame(dec).drop_duplicates("id").set_index("id")
    d["direction"] = d["direction"].str.lower().str.strip()
    d = d[d["direction"].isin(["long", "short", "flat"])].join(key, how="inner")
    outs = {mk: carrier(sym, pv) for mk, (sym, pv) in MARKETS.items()}
    lg = np.array([outs[m].loc[pd.Timestamp(s), "long"] for m, s in zip(d["market"], d["session"])])
    sh = np.array([outs[m].loc[pd.Timestamp(s), "short"] for m, s in zip(d["market"], d["session"])])
    d["long_ret"], d["short_ret"] = lg, sh
    d["call_ret"] = np.where(d["direction"] == "long", lg, np.where(d["direction"] == "short", sh, 0.0))
    d["skill"] = d["call_ret"] - d["long_ret"]
    rng = np.random.default_rng(1)
    dirs = d["direction"].to_numpy()
    perm = np.empty(10000)
    for i in range(10000):
        q = rng.permutation(dirs)
        c = np.where(q == "long", lg, np.where(q == "short", sh, 0.0))
        perm[i] = (c - lg).mean()
    s = d["skill"].to_numpy()
    rec = d["recognized"].astype(bool) if "recognized" in d else pd.Series(False, index=d.index)
    res = {"protocol_sha256": h, "graded": int(len(d)), "missing": int(400 - len(d)),
           "skill_bp_per_call": float(1e4 * s.mean()), "skill_t": _t(s), "perm_pct": float((perm < s.mean()).mean()),
           "call_bp_per_call": float(1e4 * d["call_ret"].mean()), "long_bp_per_call": float(1e4 * d["long_ret"].mean()),
           "mix": d["direction"].value_counts(normalize=True).round(3).to_dict(),
           "by_market": {m: {"n": int(len(g)), "skill_bp": float(1e4 * g["skill"].mean()), "t": _t(g["skill"].to_numpy())}
                         for m, g in d.groupby("market")},
           "recognized_share": float(rec.mean()),
           "skill_t_unrecognized": _t(d.loc[~rec, "skill"].to_numpy()),
           "by_confidence": {int(c): {"n": int(len(g)), "skill_bp": float(1e4 * g["skill"].mean())}
                             for c, g in d.groupby("confidence")},
           "hit_rate_directional": float((d.loc[d["direction"] != "flat", "call_ret"] > 0).mean()),
           "by_half": {h2: {"n": int(len(g)), "skill_bp": float(1e4 * g["skill"].mean()), "t": _t(g["skill"].to_numpy())}
                       for h2, g in d.groupby(np.where(pd.to_datetime(d["session"]) < "2018-01-01", "2011-2017", "2018-2025"))}}
    ok = (res["skill_t"] >= 2.0 and res["perm_pct"] >= 0.975 and all(v["skill_bp"] > 0 for v in res["by_market"].values())
          and res["skill_t_unrecognized"] >= 1.65)
    res["verdict"] = "SKILL (confirm on post-cutoff data + forward)" if ok else "NO EVIDENCE of discretionary skill"
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "result.json").write_text(json.dumps(res, indent=2, default=str))
    d.reset_index().drop(columns=[], errors="ignore").to_csv(OUT / "calls_graded.csv", index=False)
    if not any(v.get("protocol_sha256") == h for v in ledger.read(ledger.VERDICTS)):
        ledger.append(ledger.VERDICTS, [{"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "family": FAM,
                                         "stage": "exploration", "protocol_sha256": h, "verdict": res["verdict"]}])
    print(json.dumps(res, indent=2, default=str))


if __name__ == "__main__":
    {"make": make, "grade": grade}[sys.argv[1]](Path(sys.argv[2]))

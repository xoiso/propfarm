"""screen1500: two-round screen of 1500 generated non-chart-pattern rules (results/studies/screen1500/protocol.md).

    python scripts/screen1500.py freeze   # write rules.json, record protocol + rules + pinned-code hashes, 1500 trials
    python scripts/screen1500.py audit    # lookahead audit of ALL 1500 rules on synthetic data (must be 0)
    python scripts/screen1500.py run      # consistency check -> round 1 (2010-2017) -> round 2 (2018-2025); ONCE
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from propfarm.data.sessions import trading_day  # noqa: E402
from propfarm.engine import vault  # noqa: E402
from propfarm.engine.backtest import ExecConfig  # noqa: E402
from propfarm.engine.fast import Market, simulate_fast  # noqa: E402
from propfarm.lab import ledger  # noqa: E402
from propfarm.lab.data import load_research, read_ext  # noqa: E402
from propfarm.lab.execution import ExecutionModel  # noqa: E402
from propfarm.lab.provenance import code_hash, data_hash, sha, text_bytes  # noqa: E402
from propfarm.lab.registry import Context, Family  # noqa: E402
from propfarm.strategies import wide  # noqa: E402
from propfarm.strategies.common import Days  # noqa: E402

OUT = ROOT / "results" / "studies" / "screen1500"
PROTOCOL, RULES, AUDIT = OUT / "protocol.md", OUT / "rules.json", OUT / "audit.json"
FAM = "screen1500@v1"
MARKETS = {"NQ": "MNQX", "ES": "ESX", "RTY": "RTYX"}
R1 = ("2010-06-01", "2018-01-01", ("NQ", "ES"))
R2 = ("2018-01-01", "2025-09-01", ("NQ", "ES", "RTY"))
NULL_REPS, NULL_SEED = 1000, 12345
YAHOO = ("VIX", "VIX3M", "DXY", "TNX", "TLT", "HYG", "SPY")
PINNED = ["propfarm/strategies/wide.py", "propfarm/strategies/common.py", "propfarm/strategies/macro.py",
          "propfarm/strategies/rebalance.py", "propfarm/engine/fast.py", "propfarm/engine/backtest.py",
          "propfarm/engine/vault.py", "propfarm/data/sessions.py", "propfarm/lab/execution.py", "propfarm/lab/data.py",
          "propfarm/lab/registry.py", "propfarm/lab/audit.py", "tests/synth.py", "config/execution.yaml",
          "config/instruments.yaml", "config/macro_calendar.yaml", "config/vault.yaml", "scripts/screen1500.py"]
RUN_START = "screen1500@v1:run-started"
CLOCKS = ("18:00", "18:01", "02:00", "02:01", "09:25", "09:30", "09:31", "10:30", "12:00", "12:01", "15:00", "15:01",
          "15:55", "16:00", "16:30")


def _pinned() -> dict:
    return {f: sha(text_bytes(ROOT / f))[:16] for f in PINNED}


def _hashes() -> tuple[str, str]:
    return sha(text_bytes(PROTOCOL)), sha(text_bytes(RULES))


def freeze() -> None:
    if any(r.get("family") == FAM for r in ledger.read(ledger.TRIALS)):
        raise SystemExit("already frozen - the rule set can never be regenerated or changed")
    rules = wide.generate()
    RULES.write_text(json.dumps(rules, indent=0, sort_keys=True))
    hp, hr = _hashes()
    pin = _pinned()
    ledger.append(ledger.TRIALS, [{"family": FAM, "stage": "screen", "variant": r["id"], "params": r,
                                   "protocol_sha256": hp, "rules_sha256": hr, "pinned": pin, "code_hash": code_hash()}
                                  for r in rules])
    print(f"frozen {len(rules)} rules; protocol {hp[:12]} rules {hr[:12]}")


def _frozen() -> list[dict]:
    recs = [r for r in ledger.read(ledger.TRIALS) if r.get("family") == FAM]
    if not recs:
        raise SystemExit("not frozen yet: run `freeze` first")
    hp, hr = _hashes()
    if (hp, hr) != (recs[0]["protocol_sha256"], recs[0]["rules_sha256"]):
        raise SystemExit("protocol.md or rules.json changed after freezing - refusing to run")
    changed = [f for f, h in _pinned().items() if recs[0]["pinned"].get(f) != h]
    if changed:
        raise SystemExit(f"code/config that defines the rules changed after freezing: {changed} - refusing to run")
    if recs[0]["code_hash"] != code_hash():
        raise SystemExit("project code changed after freezing (code_hash) - refusing to run")
    return json.loads(RULES.read_text())


def _synthetic(days: int, seed: int):
    """Synthetic market with RANDOM volume (the stock synth has constant volume, so volume conditions would never
    fire and the audit would have no power on them)."""
    from propfarm.data.resample import resample
    from tests.synth import make, make_ext
    m1, _ = make(days=days, seed=seed)
    m1 = m1.copy()
    rng = np.random.default_rng(seed + 17)
    day = pd.Index(trading_day(m1.index))
    u = day.unique()
    k = pd.Series(np.exp(rng.normal(0, 0.6, len(u))), index=u).reindex(day).to_numpy()    # busy and quiet days
    m1["volume"] = np.round(rng.integers(20, 400, len(m1)) * k)
    d1 = resample(m1, "1d")
    return m1, d1, make_ext(d1, list(wide.EXT), seed=seed)


def _family(rules: list[dict]) -> Family:
    by_id = {r["id"]: r for r in rules}
    return Family("screen1500", 1, "screen1500 generated rules", {"rule_id": sorted(by_id)},
                  lambda c, p: wide.signals(c.days, c.d1, c.ext, by_id[p["rule_id"]]), ext=wide.EXT)


def audit() -> None:
    from propfarm.data.sessions import ET
    from propfarm.lab.audit import audit as run_audit, cutoffs
    rules = _frozen()
    fam = _family(rules)
    m1, d1, ext = _synthetic(330, 1)
    ctx = Context(m1, d1, ext)
    cuts = cutoffs(ctx, n_random=12, seed=0)
    days = pd.DatetimeIndex(m1.index.tz_convert(ET).normalize().unique())[40:-5]
    rng = np.random.default_rng(7)
    for c in CLOCKS:                                                     # every decision clock the rules use
        h, m = map(int, c.split(":"))
        for _ in range(2):
            cuts.append((days[rng.integers(0, len(days))] + pd.Timedelta(hours=h, minutes=m)).tz_convert("UTC"))
    t = time.time()
    fails = run_audit([(fam, {"rule_id": r["id"]}) for r in rules], ctx, sorted(cuts))
    res = {"rules_sha256": _hashes()[1], "pinned": _pinned(), "cases": len(rules), "cutoffs": len(cuts),
           "failures": fails, "seconds": round(time.time() - t)}
    AUDIT.write_text(json.dumps(res, indent=1))
    print(f"{len(fails)} lookahead failures across {len(rules)} rules x {len(cuts)} cutoffs")


def _tstat(x: np.ndarray) -> float:
    sd = x.std(ddof=1)
    return float(np.sqrt(len(x)) * x.mean() / sd) if len(x) > 1 and sd > 0 else float("nan")


def _market_env(m1: pd.DataFrame, d1: pd.DataFrame, ext: dict, sym: str) -> dict:
    """Per-market state: features + per-window LONG-every-session trade table (gross, costs) from the engine."""
    days = Days(m1, d1)
    mkt, em = Market(m1, ExecConfig(qty=1, flat_et="16:44")), ExecutionModel.load(sym)
    D = pd.DatetimeIndex(days.days)
    tables = {}
    for w in wide.WINDOWS:
        t = simulate_fast(mkt, wide.window_signals(days, w), em)
        pos = D.get_indexer(pd.DatetimeIndex(trading_day(pd.DatetimeIndex(t["entry_time"]))))   # naive CME dates
        assert (pos >= 0).all() and len(np.unique(pos)) == len(pos), "one trade per session expected"
        g, c = np.full(len(D), np.nan), np.full(len(D), np.nan)
        g[pos], c[pos] = t["gross_pnl"].to_numpy(), t["costs"].to_numpy()
        tables[w] = (g, c)
    return {"days": days, "d1": d1, "mkt": mkt, "em": em, "D": D, "tables": tables, "f": wide.features(days, d1, ext),
            "ext": ext, "hash": {"m1": data_hash(m1), "d1": data_hash(d1)},
            "tdays": pd.DatetimeIndex(sorted(set(trading_day(m1.index))))}


def _env() -> dict:
    ext = {k: vault.split_bars(v)[0] for k, v in read_ext(YAHOO).items()}
    raw = {mk: load_research(sym) for mk, sym in MARKETS.items()}
    ext["FUT_NQ"], ext["FUT_ES"] = raw["NQ"][1], raw["ES"][1]
    return {mk: _market_env(*raw[mk], ext, sym) for mk, sym in MARKETS.items()}


def _rule_pnl(e: dict, rule: dict, start: str, end: str):
    """(session positions, gross, net) of the rule's trades in [start, end) from the per-window tables."""
    g, c = e["tables"][rule["window"]]
    d = 1.0 if rule["dir"] == "long" else -1.0
    inwin = (e["D"] >= start) & (e["D"] < end)
    pos = np.flatnonzero(wide.mask(rule, e["f"]) & inwin & np.isfinite(g))
    gross = d * g[pos]
    return pos, gross, gross - c[pos]


def _consistency(env: dict, rules: list[dict]) -> int:
    """Fast per-session path == signals + engine, trade for trade, on real data (60 random rules, all markets).
    Prints only match / mismatch - no P&L."""
    rng = np.random.default_rng(3)
    pick = [rules[i] for i in rng.choice(len(rules), 60, replace=False)]
    bad = 0
    for mk, e in env.items():
        for r in pick:
            pos, gross, net = _rule_pnl(e, r, "2000-01-01", "2100-01-01")
            t = simulate_fast(e["mkt"], wide.signals(e["days"], e["d1"], e["ext"], r), e["em"])
            ok = len(t) == len(pos) and np.allclose(t["net_pnl"].to_numpy(), net, atol=1e-6) \
                and np.allclose(t["gross_pnl"].to_numpy(), gross, atol=1e-6)
            bad += 0 if ok else 1
    return bad


def run() -> None:
    rules = _frozen()
    a = json.loads(AUDIT.read_text()) if AUDIT.exists() else None
    if not a or a["rules_sha256"] != _hashes()[1] or a.get("pinned") != _pinned() or a["failures"]:
        raise SystemExit("lookahead audit missing, stale or failed - run `audit` first")
    if any(v.get("family") == FAM for v in ledger.read(ledger.VERDICTS)):
        raise SystemExit("screen1500 has already been run once; its verdict is in the ledger - never re-run")
    t0 = time.time()
    env = _env()
    bad = _consistency(env, rules)
    print(f"consistency (fast path vs engine, 60 rules x 3 markets): {bad} mismatches ({time.time() - t0:.0f}s)")
    if bad:
        raise SystemExit("fast path disagrees with the engine - a bug; nothing evaluated")
    data = {mk: e["hash"] for mk, e in env.items()}
    data["ext"] = {k: data_hash(v) for k, v in env["NQ"]["ext"].items()}
    if any(r.get("family") == RUN_START for r in ledger.read(ledger.TRIALS)):
        raise SystemExit("screen1500 statistics were already started once - never re-run")
    ledger.append(ledger.TRIALS, [{"family": RUN_START, "stage": "screen", "protocol_sha256": _hashes()[0],
                                   "data": data, "code_hash": code_hash()}])     # before ANY statistic is computed

    def evaluate(rule, start, end, markets):
        per, pooled, tr = {}, None, {}
        for mk in markets:
            e = env[mk]
            pos, gross, net = _rule_pnl(e, rule, start, end)
            td = e["tdays"][(e["tdays"] >= start) & (e["tdays"] < end)]
            dly = pd.Series(net, index=e["D"][pos]).groupby(level=0).sum().reindex(td, fill_value=0.0)
            per[mk] = {"trades": int(len(pos)), "net": float(net.sum()), "gross": float(gross.sum()),
                       "t": _tstat(dly.to_numpy())}
            tr[mk] = (pos, gross)
            pooled = dly if pooled is None else pooled.add(dly, fill_value=0.0)
        return {"t_pooled": _tstat(pooled.to_numpy()), "net": float(pooled.sum()),
                "trades": int(sum(v["trades"] for v in per.values())), "per_market": per}, tr

    s1 = []
    for r in rules:
        o, _ = evaluate(r, *R1)
        o["survives"] = bool(o["t_pooled"] >= 2.0 and all(o["per_market"][m]["net"] > 0 for m in R1[2])
                             and o["trades"] >= 100)
        s1.append({"id": r["id"], **o})
    surv = [x["id"] for x in s1 if x["survives"]]
    k = len(surv)
    bar = max(2.0, float(norm.ppf(1 - 0.05 / k))) if k else float("nan")   # never below round 1's bar
    print(f"ROUND 1: {k} of {len(rules)} survive; round 2 bar = pooled t >= {bar:.2f} ({time.time() - t0:.0f}s)")

    by_id = {r["id"]: r for r in rules}
    rng = np.random.default_rng(NULL_SEED)
    s2 = []
    for rid in surv:
        r = by_id[rid]
        o, tr = evaluate(r, *R2)
        d = 1.0 if r["dir"] == "long" else -1.0
        n = sum(len(tr[mk][0]) for mk in R2[2])
        actual = sum(float(tr[mk][1].sum()) for mk in R2[2]) / max(n, 1)   # GROSS $/trade, pooled
        shuf, rdir = np.zeros(NULL_REPS), np.zeros(NULL_REPS)
        for mk in R2[2]:
            e = env[mk]
            pos, gross = tr[mk]
            if not len(pos):
                continue
            g = e["tables"][r["window"]][0]
            pool = np.flatnonzero(e["f"]["_nyse"] & (e["D"] >= R2[0]) & (e["D"] < R2[1]) & np.isfinite(g))
            draw = pool[rng.integers(0, len(pool), (NULL_REPS, len(pos)))]           # same window/dir, random days
            shuf += (d * g[draw]).sum(axis=1)
            sign = rng.choice([-1.0, 1.0], (NULL_REPS, len(pos)))                     # same days, random direction
            rdir += (sign * g[pos]).sum(axis=1)
        nulls = {"day_shuffle": float((actual > shuf / max(n, 1)).mean()),
                 "random_direction": float((actual > rdir / max(n, 1)).mean())} if n else {}
        o["nulls"] = nulls
        o["confirmed"] = bool(n and o["t_pooled"] >= bar and all(o["per_market"][m]["net"] > 0 for m in R2[2])
                              and all(v >= 0.95 for v in nulls.values()))
        s2.append({"id": rid, **o})
        print(f"  round 2: rule {rid} {r['conds']} {r['window']} {r['dir']}: t {o['t_pooled']:.2f}, nets "
              + ", ".join(f"{m} {o['per_market'][m]['net']:+.0f}" for m in R2[2])
              + f", nulls {nulls} -> {'CONFIRMED' if o['confirmed'] else 'no'}", flush=True)
    conf = [x["id"] for x in s2 if x["confirmed"]]
    res = {"protocol_sha256": _hashes()[0], "rules_sha256": _hashes()[1], "code_hash": code_hash(),
           "data": data, "round1_survivors": surv, "round2_bar_t": bar,
           "confirmed": conf, "round2": s2}
    OUT.joinpath("result.json").write_text(json.dumps(res, indent=1, default=str))
    flat = [{"id": x["id"], "t_pooled": x["t_pooled"], "net": x["net"], "trades": x["trades"], "survives": x["survives"],
             **{f"{m}_net": x["per_market"][m]["net"] for m in R1[2]},
             **{f"{m}_gross": x["per_market"][m]["gross"] for m in R1[2]},
             **{f"{m}_t": x["per_market"][m]["t"] for m in R1[2]},
             "conds": "+".join(by_id[x["id"]]["conds"]), "window": by_id[x["id"]]["window"],
             "dir": by_id[x["id"]]["dir"]} for x in s1]
    pd.DataFrame(flat).to_csv(OUT / "round1.csv", index=False)
    verdict = f"CONFIRMED: {conf}" if conf else "NOTHING CONFIRMED"
    ledger.append(ledger.VERDICTS, [{"family": FAM, "stage": "screen", "verdict": verdict,
                                     "protocol_sha256": _hashes()[0], "round1_survivors": k,
                                     "round2_bar_t": bar, "confirmed": conf, "data": data}])
    print(f"OVERALL: {verdict} ({time.time() - t0:.0f}s)")


if __name__ == "__main__":
    {"freeze": freeze, "audit": audit, "run": run}[sys.argv[1]]()

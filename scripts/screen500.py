"""screen500: two-round screen of 500 generated intraday rules (protocol: results/studies/screen500/protocol.md).

    python scripts/screen500.py freeze    # write rules.json, record protocol + rules hashes and 500 trials (once)
    python scripts/screen500.py audit     # lookahead audit of a stratified sample on synthetic data (must be 0)
    python scripts/screen500.py run       # round 1 (2010-2017, NQ+ES) -> round 2 (2018-2025, NQ+ES+RTY)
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
from propfarm.engine.backtest import ExecConfig  # noqa: E402
from propfarm.engine.fast import Market, simulate_fast  # noqa: E402
from propfarm.lab import ledger  # noqa: E402
from propfarm.lab.data import load_research  # noqa: E402
from propfarm.lab.execution import ExecutionModel  # noqa: E402
from propfarm.lab.provenance import code_hash, data_hash, sha, text_bytes  # noqa: E402
from propfarm.lab.registry import Context, Family  # noqa: E402
from propfarm.strategies import screen  # noqa: E402
from propfarm.strategies.common import Days  # noqa: E402

OUT = ROOT / "results" / "studies" / "screen500"
PROTOCOL, RULES, AUDIT = OUT / "protocol.md", OUT / "rules.json", OUT / "audit.json"
FAM = "screen500@v1"
MARKETS = {"NQ": "MNQX", "ES": "ESX", "RTY": "RTYX"}
R1 = ("2010-06-01", "2018-01-01", ("NQ", "ES"))
R2 = ("2018-01-01", "2025-09-01", ("NQ", "ES", "RTY"))
NULL_REPS, NULL_SEED, MIN_REPS = 200, 12345, 150
PINNED = ["propfarm/strategies/screen.py", "propfarm/strategies/common.py", "propfarm/engine/fast.py",
          "propfarm/lab/execution.py", "config/execution.yaml", "config/instruments.yaml", "scripts/screen500.py"]
CLOCKS = ("09:31", "09:35", "09:45", "10:00", "10:30", "11:00", "12:00", "13:00", "13:30", "14:30", "15:00", "15:30",
          "15:45", "15:55")


def _pinned() -> dict:
    """Everything that defines what a rule MEANS and what it costs: frozen with the rules."""
    return {f: sha(text_bytes(ROOT / f))[:16] for f in PINNED}


def _hashes() -> tuple[str, str]:
    return sha(text_bytes(PROTOCOL)), sha(text_bytes(RULES))


def freeze() -> None:
    if any(r.get("family") == FAM for r in ledger.read(ledger.TRIALS)):
        raise SystemExit("already frozen - the rule set can never be regenerated or changed")
    rules = screen.generate()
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
    return json.loads(RULES.read_text())


def _family(rules: list[dict]) -> Family:
    by_id = {r["id"]: r for r in rules}
    return Family("screen500", 1, "screen500 generated rules", {"rule_id": sorted(by_id)},
                  lambda c, p: screen.signals(c.days, c.d1, by_id[p["rule_id"]]))


def audit() -> None:
    from propfarm.lab.audit import audit as run_audit, cutoffs
    from tests.synth import make
    from propfarm.data.sessions import ET
    rules = _frozen()
    fam = _family(rules)
    m1, d1 = make(days=330, seed=1)
    ctx = Context(m1, d1)
    cuts = cutoffs(ctx, n_random=12, seed=0)
    days = pd.DatetimeIndex(m1.index.tz_convert(ET).normalize().unique())[40:-5]
    rng = np.random.default_rng(7)
    for c in CLOCKS:                                                     # every decision clock the rules use
        h, m = map(int, c.split(":"))
        cuts.append((days[rng.integers(0, len(days))] + pd.Timedelta(hours=h, minutes=m)).tz_convert("UTC"))
    t = time.time()
    fails = run_audit([(fam, {"rule_id": r["id"]}) for r in rules], ctx, sorted(cuts))
    res = {"rules_sha256": _hashes()[1], "pinned": _pinned(), "cases": len(rules), "cutoffs": len(cuts),
           "failures": fails, "seconds": round(time.time() - t)}
    AUDIT.write_text(json.dumps(res, indent=1))
    print(f"{len(fails)} lookahead failures across {len(rules)} rules x {len(cuts)} cutoffs")


def _daily(t: pd.DataFrame, days: pd.DatetimeIndex) -> pd.Series:
    if t.empty:
        return pd.Series(0.0, index=days)
    s = t.groupby(trading_day(pd.DatetimeIndex(t["exit_time"])))["net_pnl"].sum()
    return s.reindex(days, fill_value=0.0)


def _tstat(x: pd.Series) -> float:
    sd = x.std(ddof=1)
    return float(np.sqrt(len(x)) * x.mean() / sd) if len(x) > 1 and sd > 0 else float("nan")


def _limit_as_market(t: pd.DataFrame, em: ExecutionModel) -> pd.DataFrame:
    """Conservative: a limit entry pays the half spread like a market order (a limit that is already marketable when
    it arrives - e.g. the open gapped past the level - really does)."""
    if t.empty or "entry_kind" not in t:
        return t
    lim = (t["entry_kind"].astype(str) == "limit").to_numpy()
    if not lim.any():
        return t
    t = t.copy()
    n = int(lim.sum())
    ticks = (em._side_ticks(t.loc[lim, "entry_time"], np.array(["market"] * n, dtype=object))
             - em._side_ticks(t.loc[lim, "entry_time"], np.array(["limit"] * n, dtype=object)))
    extra = ticks * em.tick_value * t.loc[lim, "qty"].to_numpy()
    t.loc[lim, "costs"] = t.loc[lim, "costs"] + extra
    t.loc[lim, "net_pnl"] = t.loc[lim, "net_pnl"] - extra
    return t


def _null_gross(kind: str, t: pd.DataFrame, days: pd.DatetimeIndex, mkt: Market, em: ExecutionModel,
                reps: int, seed: int) -> np.ndarray:
    """Mean GROSS $/trade under a null (NaN for a rep that produced no trades).
    day_shuffle: same clock time, direction, stop/target distances and hold, random day of the window.
    time_shift: same day and direction, entry moved 30-180 minutes LATER but kept inside the same cash session
    (entry + hold must end by 15:55). When a trade has less than 30 minutes of room after it, it is moved 30-180
    minutes EARLIER instead (conservative: an earlier entry keeps the move that triggered the rule, which can only
    help the null). No room either way -> unchanged (the null then equals the rule: it cannot be beaten)."""
    from propfarm.data.sessions import ET
    rng = np.random.default_rng(seed)
    et = pd.DatetimeIndex(t["entry_time"]).tz_convert(ET)
    mins = (et.hour * 60 + et.minute).to_numpy()
    clock = pd.to_timedelta(mins, unit="min")
    hold = np.maximum(((pd.to_datetime(t["exit_time"]) - pd.to_datetime(t["entry_time"])).dt.total_seconds() // 60)
                      .astype(int).to_numpy(), 1)
    d = t["direction"].to_numpy()
    sd = t["risk_pts"].to_numpy()
    td = np.minimum(((t["target"] - t["entry_price"]) * t["direction"]).to_numpy(), 1e6)
    fwd_room = (15 * 60 + 55) - hold - mins                            # minutes available after the entry
    back_room = mins - (9 * 60 + 31)
    out = np.full(reps, np.nan)
    for r in range(reps):
        if kind == "day_shuffle":
            ts = (days[rng.integers(0, len(days), len(t))] + clock).tz_localize(ET, ambiguous="NaT",
                                                                                 nonexistent="NaT").tz_convert("UTC")
        else:
            u = rng.random(len(t))
            fwd = np.where(fwd_room >= 30, 30 + u * (np.minimum(fwd_room, 180) - 30), np.nan)
            back = np.where(back_room >= 30, -(30 + u * (np.minimum(back_room, 180) - 30)), 0.0)
            shift = np.where(np.isfinite(fwd), fwd, back).round().astype(int)
            ts = pd.DatetimeIndex(t["entry_time"]) + pd.to_timedelta(shift, unit="min")
        p = mkt.index.searchsorted(ts)
        ok = (~pd.isna(ts)) & (p < len(mkt.index))
        if ok.sum() == 0:
            continue
        px = mkt.o[p[ok]]
        s = pd.DataFrame({"direction": d[ok], "entry": "market", "stop": px - d[ok] * sd[ok],
                          "target": px + d[ok] * td[ok], "max_hold": hold[ok]}, index=ts[ok]).sort_index()
        res = simulate_fast(mkt, s, em)
        if len(res):
            out[r] = float(res["gross_pnl"].mean())
    return out


def run() -> None:
    rules = _frozen()
    a = json.loads(AUDIT.read_text()) if AUDIT.exists() else None
    if not a or a["rules_sha256"] != _hashes()[1] or a.get("pinned") != _pinned() or a["failures"]:
        raise SystemExit("lookahead audit missing, stale or failed - run `audit` first")
    if any(v.get("family") == FAM for v in ledger.read(ledger.VERDICTS)):
        raise SystemExit("screen500 has already been run once; its verdict is in the ledger - never re-run")
    env = {}
    for mk, sym in MARKETS.items():
        m1, d1 = load_research(sym)
        env[mk] = {"days": Days(m1, d1), "d1": d1, "mkt": Market(m1, ExecConfig(qty=1, flat_et="16:44")),
                   "em": ExecutionModel.load(sym), "tdays": pd.DatetimeIndex(sorted(set(trading_day(m1.index)))),
                   "hash": data_hash(m1)}

    def evaluate(rule, start, end, markets, keep=False):
        lo, hi = pd.Timestamp(start, tz="UTC"), pd.Timestamp(end, tz="UTC")
        per, pooled, trades = {}, None, {}
        for mk in markets:
            e = env[mk]
            s = screen.signals(e["days"], e["d1"], rule)
            s = s[(s.index >= lo) & (s.index < hi)]
            t = simulate_fast(e["mkt"], s, e["em"]) if len(s) else pd.DataFrame(columns=["net_pnl", "exit_time"])
            t = _limit_as_market(t, e["em"])
            days = e["tdays"][(e["tdays"] >= start) & (e["tdays"] < end)]
            dly = _daily(t, days)
            per[mk] = {"trades": int(len(t)), "net": float(t["net_pnl"].sum()) if len(t) else 0.0, "t": _tstat(dly)}
            trades[mk] = (t, days)
            pooled = dly if pooled is None else pooled.add(dly, fill_value=0.0)
        out = {"t_pooled": _tstat(pooled), "net": float(pooled.sum()), "trades": int(sum(v["trades"] for v in per.values())),
               "per_market": per}
        return (out, trades) if keep else out

    t0 = time.time()
    s1 = []
    for i, r in enumerate(rules):
        o = evaluate(r, *R1)
        o["survives"] = bool(o["t_pooled"] >= 2.0 and all(o["per_market"][m]["net"] > 0 for m in R1[2])
                             and o["trades"] >= 100)
        s1.append({"id": r["id"], **o})
        if (i + 1) % 50 == 0:
            print(f"  round 1: {i + 1}/{len(rules)} rules, {sum(x['survives'] for x in s1)} survivors "
                  f"({time.time() - t0:.0f}s)", flush=True)
    surv = [x["id"] for x in s1 if x["survives"]]
    k = len(surv)
    bar = max(2.0, float(norm.ppf(1 - 0.05 / k))) if k else float("nan")   # never below round 1's bar
    print(f"ROUND 1: {k} of {len(rules)} survive; round 2 bar = pooled t >= {bar:.2f}", flush=True)

    by_id = {r["id"]: r for r in rules}
    s2 = []
    for rid in surv:
        o, tr = evaluate(by_id[rid], *R2, keep=True)
        nulls = {}
        gross = sum(float(tr[mk][0]["gross_pnl"].sum()) for mk in R2[2] if len(tr[mk][0]))
        for kind in ("time_shift", "day_shuffle"):
            num, den, ok = np.zeros(NULL_REPS), 0, True
            for mk in R2[2]:
                t, days = tr[mk]
                if t.empty:
                    continue
                arr = _null_gross(kind, t, days, env[mk]["mkt"], env[mk]["em"], NULL_REPS, NULL_SEED)
                if np.isfinite(arr).sum() < MIN_REPS:
                    ok = False
                    break
                num += np.where(np.isfinite(arr), arr, np.nan) * len(t)
                den += len(t)
            pooled_null = num / max(den, 1)
            pooled_null = pooled_null[np.isfinite(pooled_null)]
            actual = gross / max(o["trades"], 1)                       # GROSS vs GROSS: same entry costs both sides
            nulls[kind] = float((actual > pooled_null).mean()) if ok and den and len(pooled_null) >= MIN_REPS \
                else float("nan")
        o["nulls"] = nulls
        o["confirmed"] = bool(o["t_pooled"] >= bar and all(o["per_market"][m]["net"] > 0 for m in R2[2])
                              and all(v >= 0.95 for v in nulls.values()))
        s2.append({"id": rid, **o})
        print(f"  round 2: rule {rid}: t {o['t_pooled']:.2f}, nets "
              + ", ".join(f"{m} {o['per_market'][m]['net']:+.0f}" for m in R2[2])
              + f", nulls {nulls} -> {'CONFIRMED' if o['confirmed'] else 'no'}", flush=True)
        o["confirmed"] = bool(o["confirmed"] and all(v == v for v in nulls.values()))
    conf = [x["id"] for x in s2 if x["confirmed"]]
    res = {"protocol_sha256": _hashes()[0], "rules_sha256": _hashes()[1], "code_hash": code_hash(),
           "data": {mk: e["hash"] for mk, e in env.items()}, "round1_survivors": surv, "round2_bar_t": bar,
           "confirmed": conf, "round2": s2}
    OUT.joinpath("result.json").write_text(json.dumps(res, indent=1, default=str))
    flat = [{"id": x["id"], "t_pooled": x["t_pooled"], "net": x["net"], "trades": x["trades"], "survives": x["survives"],
             **{f"{m}_net": x["per_market"][m]["net"] for m in R1[2]}, **{f"{m}_t": x["per_market"][m]["t"] for m in R1[2]},
             **{k2: v for k2, v in by_id[x["id"]].items() if k2 != "id"}} for x in s1]
    pd.DataFrame(flat).to_csv(OUT / "round1.csv", index=False)
    verdict = f"CONFIRMED: {conf}" if conf else "NOTHING CONFIRMED"
    if not any(v.get("family") == FAM for v in ledger.read(ledger.VERDICTS)):
        ledger.append(ledger.VERDICTS, [{"family": FAM, "stage": "screen", "verdict": verdict,
                                         "protocol_sha256": _hashes()[0], "round1_survivors": k,
                                         "round2_bar_t": bar, "confirmed": conf}])
    print(f"OVERALL: {verdict} ({time.time() - t0:.0f}s)")


if __name__ == "__main__":
    {"freeze": freeze, "audit": audit, "run": run}[sys.argv[1]]()

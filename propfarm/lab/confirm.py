"""One-look confirmation of a preregistered candidate on the VAULT.

The vault (config/vault.yaml start onward) has never been searched. A candidate (config/candidates.yaml) is frozen
before opening it; its definition hash is logged; each component family can touch the vault only once, ever.

Protocol per component: run its frozen grid over the research period, make ONE more walk-forward pick exactly as the
folds do (best train t-stat on the `train_days` research days before the last `val_days`; confirmed if the pick made
money on the last `val_days` with enough trades - else it stands aside), then trade that pick through the vault with
the same engine, costs and Lucid rules. The basket = the sum of its components (1 micro each).
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from ..data import store
from ..data.sessions import trading_day
from ..engine import vault as vault_mod
from ..engine.backtest import ExecConfig
from ..engine.fast import Market, simulate_fast
from ..farm import economics
from ..farm import simulator as farm
from . import ledger, prereg, provenance
from .data import check_ext_coverage, read_ext
from .execution import ExecutionModel
from .pipeline import _stats, _t, trades_in
from .registry import FAMILIES, Context

ROOT = Path(__file__).resolve().parents[2]
CANDIDATES = ROOT / "config" / "candidates.yaml"
OUT = ROOT / "results" / "vault"


def load(name: str, path: Path = CANDIDATES) -> dict:
    c = yaml.safe_load(path.read_text())[name]
    c["definition_hash"] = hashlib.sha256(json.dumps(c, sort_keys=True).encode()).hexdigest()[:16]
    return c


def _family(key: str):
    name, ver = key.split("@v")
    f = FAMILIES[name]
    if f.version != int(ver):
        raise ValueError(f"{key}: registry has {f.key}")
    return f


def used_families(log: list[dict]) -> set[str]:
    """Family NAMES (any version) that have touched the vault."""
    out = set()
    for e in log:
        out |= {str(k).split("@")[0] for k in (e.get("components") or [e.get("family")]) if k}
    return out


def _write_log_atomic(entries: list[dict]) -> None:
    vault_mod.LOG.parent.mkdir(parents=True, exist_ok=True)
    tmp = vault_mod.LOG.with_suffix(".tmp")
    tmp.write_text(json.dumps(entries, indent=2, default=str))
    os.replace(tmp, vault_mod.LOG)


def _full_session_days(m1: pd.DataFrame, days: pd.Index) -> pd.Index:
    """Drop a trailing trading day that has no bar at or after 15:59 ET (a partial last day in the data)."""
    if not len(days):
        return days
    et = m1.index[pd.Index(trading_day(m1.index)) == days[-1]].tz_convert("America/New_York")
    closes = ((et.hour == 15) & (et.minute == 59)) | (et.hour == 16)
    return days if closes.any() else days[:-1]


def pick_live(fam, trades: dict[int, pd.DataFrame], variants: list[dict], days: pd.Index, rc: dict) -> dict:
    wf, sel = rc["walk_forward"], rc["selection"]
    tr_days = days[-(wf["train_days"] + wf["val_days"]):-wf["val_days"]]
    va_days = days[-wf["val_days"]:]
    best, best_t = None, -np.inf
    for i in range(len(variants)):
        t = trades_in(trades[i], tr_days)
        if len(t) >= sel["min_train_trades"]:
            tv = _t(t.net_pnl)
            if tv == tv and tv > best_t:
                best, best_t = i, tv
    if best is None:
        return {"action": "stand aside (no variant with enough train trades)"}
    v = trades_in(trades[best], va_days)
    row = {"pick": variants[best], "index": best, "train_t": float(best_t),
           "val_exp": float(v.net_pnl.mean()) if len(v) else float("nan"), "val_trades": len(v),
           "train": f"{tr_days[0].date()}..{tr_days[-1].date()}", "val": f"{va_days[0].date()}..{va_days[-1].date()}"}
    ok = len(v) >= sel["min_val_trades"] and v.net_pnl.mean() > 0
    return {**row, "action": "trade" if ok else "stand aside (failed validation)"}


def confirm(name: str, one_look: bool = False, m1_all: pd.DataFrame | None = None, d1_all: pd.DataFrame | None = None,
            vault_start: str | None = None, cand_path: Path = CANDIDATES, out_root: Path = OUT,
            ledger_root: Path | None = None, progress=print) -> dict:
    if not one_look:
        raise RuntimeError("Opening the vault is ONE look per candidate. Re-run with --one-look to confirm.")
    cand = load(name, cand_path)
    lock = vault_mod.LOG.with_suffix(".lock")
    lock.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        raise RuntimeError(f"Another vault confirmation is running (lock {lock}). If none is, delete the lock file.")
    os.close(fd)
    try:
        return _confirm(name, cand, m1_all, d1_all, vault_start, out_root, ledger_root, progress)
    finally:
        lock.unlink(missing_ok=True)


def _check_before_opening(name: str, cand: dict, kc: dict, rc: dict, vstart: pd.Timestamp) -> dict:
    log = vault_mod.log()
    if any(e.get("candidate_id") == name for e in log):
        raise RuntimeError(f"Vault already opened for {name}: one look only.")
    names = {k.split("@")[0] for k in cand["components"]}
    spent = used_families(log) & names
    if spent:
        raise RuntimeError(f"{sorted(spent)} already touched the vault; they can never be confirmed again.")
    bad = names & set(vault_mod.config().get("contaminated", []))
    if bad:
        raise RuntimeError(f"{sorted(bad)} saw vault-period data before (contaminated) - not confirmable on the vault.")
    req = cand.get("requires", {})
    if req.get("kill_criteria_version") is not None and kc.get("version") != req["kill_criteria_version"]:
        raise RuntimeError(f"kill criteria are v{kc.get('version')}, candidate was frozen under v{req['kill_criteria_version']}")
    flat = {**rc["walk_forward"], **rc["selection"]}
    for k, v in req.get("research", {}).items():
        if flat.get(k) != v:
            raise RuntimeError(f"research config {k}={flat.get(k)} differs from the frozen candidate ({v})")
    if req.get("vault_start") and pd.Timestamp(req["vault_start"]) != vstart:
        raise RuntimeError(f"vault start {vstart.date()} differs from the frozen candidate ({req['vault_start']})")
    specs = {}
    for key in cand["components"]:
        fam = _family(key)
        p = prereg.PREREG / f"{fam.key}.json"
        if p.exists() and json.loads(p.read_text())["spec_hash"] != fam.spec_hash():
            raise RuntimeError(f"{key}: spec changed since its preregistration - it is not the tested strategy")
        specs[key] = fam.spec_hash()
    return specs


def _confirm(name, cand, m1_all, d1_all, vault_start, out_root, ledger_root, progress) -> dict:
    kc, rc = yaml.safe_load(prereg.KILL.read_text()), yaml.safe_load(prereg.RESEARCH.read_text())
    vstart = pd.Timestamp(vault_start or vault_mod.config()["start"])
    specs = _check_before_opening(name, cand, kc, rc, vstart)
    m1_all = store.read(cand["symbol"], "1m") if m1_all is None else m1_all
    d1_all = store.read(cand["symbol"], "1d") if d1_all is None else d1_all
    m1_r, m1_v = vault_mod.split_bars(m1_all, str(vstart.date()))
    d1_r, _ = vault_mod.split_bars(d1_all, str(vstart.date()))
    rdays = pd.Index(sorted(set(trading_day(m1_r.index))))[1:-1]
    vdays = _full_session_days(m1_v, pd.Index(sorted(set(trading_day(m1_v.index)))))
    lc = kc["lucid"]
    em = ExecutionModel.load(cand["symbol"])
    cfg = ExecConfig(qty=int(lc.get("base_contracts_micros", 1)), flat_et=str(lc["flat_by_et"]))
    mkt_r, mkt_all = Market(m1_r, cfg), Market(m1_all, cfg)
    ext_names = sorted({n for key in cand["components"] for n in _family(key).ext})
    ext_all = read_ext(ext_names)
    check_ext_coverage(ext_all, m1_all)                       # the vault look must not reuse a stale close
    ext_r = {n: vault_mod.split_bars(df, str(vstart.date()))[0] for n, df in ext_all.items()}
    ctx_r, ctx_all = Context(m1_r, d1_r, ext_r), Context(m1_all, d1_all, ext_all)

    comps, day_tables, vault_trades = {}, [], []
    for key in cand["components"]:
        fam = _family(key)
        variants = fam.variants()
        progress(f"  {key}: selecting on the research period ({len(variants)} variants)")
        trades = {i: simulate_fast(mkt_r, fam.signals(ctx_r, p), em) for i, p in enumerate(variants)}
        pick = pick_live(fam, trades, variants, rdays, rc)
        if pick["action"] == "trade":
            t = simulate_fast(mkt_all, fam.signals(ctx_all, pick["pick"]), em)
            t = t[pd.Index(trading_day(pd.DatetimeIndex(t["entry_time"]))).isin(vdays)] if len(t) else t
            vault_trades.append(t.assign(component=key))
            day_tables.append(farm.day_table(t, vdays))
            pick["vault"] = {**_stats(t), "daily_t": _daily_t(farm.day_table(t, vdays)["pnl"])}
        comps[key] = pick
    if day_tables:
        basket = sum(day_tables)            # 1 micro per component, separate positions
    else:
        basket = pd.DataFrame({"pnl": 0.0, "low": 0.0}, index=vdays)
    trades_all = pd.concat(vault_trades) if vault_trades else pd.DataFrame()
    n_live = sum(1 for c in comps.values() if c["action"] == "trade")
    eq = pd.concat([pd.Series([0.0]), basket["pnl"].cumsum().reset_index(drop=True)])     # equity starts at 0
    res = {"candidate": name, "definition_hash": cand["definition_hash"], "components": comps,
           "vault": f"{vdays[0].date()}..{vdays[-1].date()}", "days": len(vdays),
           "basket": {"trades": int(len(trades_all)), "net": float(basket["pnl"].sum()),
                      "daily_t": _daily_t(basket["pnl"]),
                      "annual_sharpe": float(basket["pnl"].mean() / basket["pnl"].std(ddof=1) * np.sqrt(252))
                      if basket["pnl"].std(ddof=1) > 0 else float("nan"),
                      "max_drawdown": float((eq - eq.cummax()).min()), "worst_day": float(basket["pnl"].min())},
           "live_components": n_live,
           "eval_gate": {p: farm.eval_gate(basket, farm.load_rules(p), concurrent=max(n_live, 1), **lc["eval_gate"])
                         for p in lc["profiles"]} if "eval_gate" in lc else {}}
    bar = cand["pass_bar"]
    checks = {"daily t-stat >= %.1f" % bar["daily_t_ge"]: res["basket"]["daily_t"] >= bar["daily_t_ge"],
              "net > 0": res["basket"]["net"] > bar["net_gt"]}
    if "money_gate" in lc:          # kill criteria v5: expected $ per eval decides; the eval gate is information
        mg = lc["money_gate"]
        res["money_gate"] = {p: economics.money_gate(basket, p, concurrent=max(n_live, 1), **mg) for p in lc["profiles"]}
        for p, r in res["money_gate"].items():
            checks[f"{p}: expected $ per eval >= {mg['ev_per_eval_ge']:.0f} at best size"] = \
                bool(r["ev_per_eval"] == r["ev_per_eval"] and r["ev_per_eval"] >= mg["ev_per_eval_ge"])
    else:
        g = lc["eval_gate"]
        for p, r in res["eval_gate"].items():
            checks[f"{p}: eval pass rate >= {g['pass_rate_ge']:.0%} at best size"] = r["pass_rate"] >= g["pass_rate_ge"]
            checks[f"{p}: at least as many evals passed as failed"] = r["pass_rate"] >= r["fail_rate"]
    res["checks"] = {k: bool(v) for k, v in checks.items()}
    res["verdict"] = "CONFIRMED" if all(checks.values()) else "NOT CONFIRMED"
    res["opened_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    res["fingerprints"] = {"spec_hashes": specs, "code_hash": provenance.code_hash(),
                           "config_hashes": provenance.config_hashes(), "data_hash_research": provenance.data_hash(m1_r),
                           "data_hash_vault": provenance.data_hash(m1_v), "kill_criteria_version": kc.get("version"),
                           **({"data_hash_ext": {n: provenance.data_hash(df) for n, df in ext_all.items()}} if ext_all else {})}
    text = report(res, cand)                                  # everything built in memory BEFORE anything is written

    entries = vault_mod.log()                                 # re-check just before recording the one look
    if any(e.get("candidate_id") == name for e in entries):
        raise RuntimeError(f"Vault already opened for {name}: one look only.")
    entries.append({"candidate_id": name, "components": cand["components"], "definition_hash": cand["definition_hash"],
                    "params": {k: v.get("pick") for k, v in comps.items()}, "opened_utc": res["opened_utc"],
                    "result": res})                           # the FULL result lives in the log itself
    _write_log_atomic(entries)
    ledger.append(ledger.VERDICTS, [{"family": f"confirm:{name}", "stage": "vault", "verdict": res["verdict"],
                                     "components": cand["components"], "basket": res["basket"]}], ledger_root)
    d = out_root / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "result.json").write_text(json.dumps(res, indent=2, default=str))
    (d / "report.md").write_text(text)
    if len(trades_all):
        trades_all.to_csv(d / "vault_trades.csv", index=False)
    return res


def _daily_t(p: pd.Series) -> float:
    p = pd.Series(p, dtype=float)
    return float(np.sqrt(len(p)) * p.mean() / p.std(ddof=1)) if len(p) > 1 and p.std(ddof=1) > 0 else float("nan")


def report(res: dict, cand: dict) -> str:
    b = res["basket"]
    L = [f"# Vault confirmation: {res['candidate']} - **{res['verdict']}**", "",
         f"_Vault {res['vault']} ({res['days']} trading days) | definition {res['definition_hash']} | opened "
         f"{res['opened_utc']} - ONE look_", "", "## Hypothesis", " ".join(cand["hypothesis"].split()), "",
         "## Checks (all must hold)"] + [f"- {'OK ' if v else 'NO '} {k}" for k, v in res["checks"].items()] + [
         "", "## Basket (1 micro per component, all Lucid rules)",
         f"- trades {b['trades']} | net ${b['net']:,.2f} | daily t {b['daily_t']:.2f} | annualised Sharpe "
         f"{b['annual_sharpe']:.2f} | max drawdown ${b['max_drawdown']:,.2f} | worst day ${b['worst_day']:,.2f}", "",
         f"## Lucid eval gate on the vault year ({res['live_components']} live components; size = micros PER component)"] + [
         f"- {p}: best size {r['best_size']} micros each -> pass {r['pass_rate']:.0%}, fail {r['fail_rate']:.0%} "
         f"({r.get('evals', 0)} evals)" for p, r in res["eval_gate"].items()] + ([
         "", "## Lucid money gate (kill criteria v5): expected $ per eval bought, bootstrapping the vault days"] + [
         f"- {p}: best size {r['size']} micros each ({r['policy']} payouts) -> ${r['ev_per_eval']:,.0f} per eval, "
         f"pass {r['p_pass']:.0%}" for p, r in res.get("money_gate", {}).items()] if res.get("money_gate") else []) + [
         "", "## Components"]
    for k, c in res["components"].items():
        line = f"- {k}: {c['action']}"
        if "pick" in c:
            line += f" | pick {json.dumps(c['pick'])} | train t {c['train_t']:.2f} | validation ${c['val_exp']:.2f}/trade"
        if "vault" in c:
            v = c["vault"]
            line += (f" | VAULT: {v['trades']} trades, ${v['net']:,.2f} net, "
                     f"${v['expectancy'] if v['trades'] else 0:.2f}/trade, daily t {v['daily_t']:.2f}")
        L.append(line)
    return "\n".join(L) + "\n"

"""Evaluate ONE preregistered family end-to-end and issue PASS / FAIL / INCONCLUSIVE.

1. Preregistration check (spec, kill criteria, walk-forward design frozen).
2. Every grid variant simulated once on PRE-VAULT data -> each is a ledger trial.
3. Rolling walk-forward: per fold select on TRAIN (prespecified score), confirm on VALIDATION (else stand aside),
   record the untouched TEST. The verdict uses only the stitched TEST trades.
4. Diagnostics on the stitched test: cost stress, null tests, parameter robustness, regimes, ablations,
   deflated Sharpe vs number of family evaluations ever run, PBO.
5. Kill criteria applied mechanically -> verdict + reasons. Manifest + report + ledger records saved.
"""
from __future__ import annotations

import json
import zlib
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from ..data.sessions import ET, add_session_markers, trading_day
from ..engine import metrics
from ..engine import vault as vault_mod
from ..engine.backtest import ExecConfig
from ..engine.fast import Market, simulate_fast
from ..engine.research import trades_in
from ..farm import economics
from ..farm import simulator as farm
from ..strategies.common import asof_before
from . import ledger, prereg, provenance
from .data import check_ext_coverage
from .execution import ExecutionModel
from .registry import Context, Family

ROOT = Path(__file__).resolve().parents[2]
RUNS = ROOT / "results" / "runs"


# ------------------------------------------------------------------ walk-forward
@dataclass
class Fold:
    k: int
    train: pd.Index
    val: pd.Index
    test: pd.Index


def make_folds(days: pd.Index, wf: dict) -> list[Fold]:
    tr, va, te = wf["train_days"], wf["val_days"], wf["test_days"]
    out, s, k = [], 0, 0
    while s + tr + va + te <= len(days):
        out.append(Fold(k, days[s:s + tr], days[s + tr:s + tr + va], days[s + tr + va:s + tr + va + te]))
        s += te
        k += 1
    rest = len(days) - (s + tr + va)
    if "final_test_min_days" in wf and rest >= wf["final_test_min_days"]:
        out.append(Fold(k, days[s:s + tr], days[s + tr:s + tr + va], days[s + tr + va:]))
    return out


def _t(pnl: pd.Series) -> float:
    n = len(pnl)
    return float(np.sqrt(n) * pnl.mean() / pnl.std(ddof=1)) if n > 1 and pnl.std(ddof=1) > 0 else np.nan


def _stats(t: pd.DataFrame) -> dict:
    if t.empty:
        return {"trades": 0, "expectancy": np.nan, "t_stat": np.nan, "profit_factor": np.nan, "net": 0.0, "gross": 0.0}
    w, l = t.net_pnl[t.net_pnl > 0].sum(), -t.net_pnl[t.net_pnl <= 0].sum()
    return {"trades": len(t), "expectancy": float(t.net_pnl.mean()), "t_stat": _t(t.net_pnl),
            "profit_factor": float(w / l) if l > 0 else np.inf, "net": float(t.net_pnl.sum()),
            "gross": float(t.gross_pnl.sum()), "costs": float(t.costs.sum()), "win_rate": float((t.net_pnl > 0).mean())}


# ------------------------------------------------------------------ nulls
def _null_runs(kind: str, t: pd.DataFrame, test_days: pd.Index, mkt: Market, em: ExecutionModel,
               reps: int, seed: int) -> np.ndarray:
    """Mean net $/trade under a null: 'day_shuffle' (same clock time/direction/distances, random day),
    'random_direction' (same entries, coin-flip direction), 'time_shift' (same day, entry DELAYED 30-180 min).
    time_shift only moves entries later: moving an entry earlier while keeping its direction would hand the null
    the future (a breakout's direction is decided by the move that has not happened yet at the earlier time)."""
    rng = np.random.default_rng(seed)
    if t.empty:
        return np.array([])
    et = pd.DatetimeIndex(t["entry_time"]).tz_convert(ET)
    clock = pd.to_timedelta(et.hour * 60 + et.minute, unit="min")
    hold = np.maximum(((pd.to_datetime(t["exit_time"]) - pd.to_datetime(t["entry_time"])).dt.total_seconds() // 60).astype(int).to_numpy(), 1)
    d = t["direction"].to_numpy()
    sd = t["risk_pts"].to_numpy()
    td = np.minimum(((t["target"] - t["entry_price"]) * t["direction"]).to_numpy(), 1e6)
    days = pd.DatetimeIndex(test_days)
    out = []
    for _ in range(reps):
        if kind == "day_shuffle":
            ts = (days[rng.integers(0, len(days), len(t))] + clock).tz_localize(ET, ambiguous="NaT", nonexistent="NaT").tz_convert("UTC")
            dd = d
        elif kind == "random_direction":
            ts = pd.DatetimeIndex(t["entry_time"])
            dd = rng.choice([-1, 1], len(t))
        else:
            shift = rng.integers(30, 181, len(t))                    # forward only (see docstring)
            ts = pd.DatetimeIndex(t["entry_time"]) + pd.to_timedelta(shift, unit="min")
            dd = d
        p = mkt.index.searchsorted(ts)
        ok = (~pd.isna(ts)) & (p < len(mkt.index))
        if ok.sum() == 0:
            continue
        px = mkt.o[p[ok]]
        s = pd.DataFrame({"direction": dd[ok], "entry": "market", "stop": px - dd[ok] * sd[ok],
                          "target": px + dd[ok] * td[ok], "max_hold": hold[ok]}, index=ts[ok]).sort_index()
        r = simulate_fast(mkt, s, em)
        out.append(r["net_pnl"].mean() if len(r) else np.nan)
    return np.array(out)


# ------------------------------------------------------------------ regimes
def regime_table(t: pd.DataFrame, ctx: Context) -> pd.DataFrame:
    """Performance by regime. Labels use only information available before each trade's day."""
    if t.empty:
        return pd.DataFrame()
    D = ctx.days
    tday = pd.Index(trading_day(pd.DatetimeIndex(t["entry_time"])))
    pct = D.sig_pct.reindex(tday).to_numpy()
    close = ctx.d1["close"].copy()
    close.index = close.index.tz_localize(None) if close.index.tz is not None else close.index
    r20 = np.log(close).diff(20)
    s20 = np.log(close).diff().rolling(20).std() * np.sqrt(20)
    z = asof_before(r20 / s20, pd.Index(tday)).to_numpy()
    lab = pd.DataFrame({
        "volatility": np.select([pct < 1 / 3, pct > 2 / 3], ["low", "high"], "mid"),
        "trend_20d": np.select([z > 1, z < -1], ["up", "down"], "range"),
        "session": add_session_markers(pd.DataFrame(index=pd.DatetimeIndex(t["entry_time"])))["session"].to_numpy(),
        "weekday": pd.DatetimeIndex(t["entry_time"]).tz_convert(ET).day_name().to_numpy(),
        "year": pd.DatetimeIndex(t["entry_time"]).year.astype(str).to_numpy(),
        "direction": np.where(t["direction"].to_numpy() == 1, "long", "short"),
    })
    rows = []
    for dim in lab.columns:
        for val, g in t.reset_index(drop=True).groupby(lab[dim].to_numpy()):
            rows.append({"dimension": dim, "regime": val, **{k: v for k, v in _stats(g).items() if k in ("trades", "expectancy", "t_stat", "profit_factor", "net")}})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ verdict
def verdict(ev: dict, kc: dict) -> tuple[str, list[str], list[str]]:
    fails, gaps = [], []
    f, p, floor = kc["fail_if_any"], kc["pass_requires_all"], kc["evidence_floor"]
    o = ev["oos"]
    if (o["expectancy"] if o["trades"] else 0.0) <= f["oos_expectancy_net_le"]:
        fails.append(f"stitched test expectancy ${o['expectancy'] if o['trades'] else 0:.2f}/trade is not positive after costs")
    if o["trades"] and o["t_stat"] < f["oos_t_stat_lt"]:
        fails.append(f"stitched test t-stat {o['t_stat']:.2f} < {f['oos_t_stat_lt']}")
    if o["trades"] and ev["cost_stress"]["expectancy"] <= f["cost_stress_expectancy_le"]:
        fails.append(f"loses money at {ev['cost_stress']['multiplier']}x costs (${ev['cost_stress']['expectancy']:.2f}/trade)")
    for k, v in ev["nulls"].items():
        if v == v and v < f["null_pctile_lt"]:
            fails.append(f"null test '{k}': beats only {v:.0%} of random alternatives")
    if ev["robustness_frac"] == ev["robustness_frac"] and ev["robustness_frac"] < f["robustness_frac_lt"]:
        fails.append(f"parameter spike: only {ev['robustness_frac']:.0%} of one-step perturbations profitable in test")
    if ev["folds_positive_frac"] == ev["folds_positive_frac"] and ev["folds_positive_frac"] < f["folds_positive_frac_lt"]:
        fails.append(f"only {ev['folds_positive_frac']:.0%} of traded walk-forward folds profitable")
    v4 = "lucid" in kc                     # v4: a Lucid breach fails that eval, not the strategy (see eval gate)
    v5 = v4 and "money_gate" in kc["lucid"]  # v5: the eval pass-rate gate is replaced by expected $ per eval
    for prof, r in ev.get("prop", {}).items():
        if r["breached"] and not v4:
            fails.append(f"prop hard constraint {prof}: {r['breach_reason']} on {r['breach_day']} "
                         f"(after {r['evals_passed']} passed eval(s))")
    cat = f["catastrophic_regime"]
    reg = ev["regimes"]
    if len(reg):
        bad = reg[(reg.trades >= cat["min_trades"]) & (reg.t_stat <= cat["t_stat_le"])]
        for _, r in bad.iterrows():
            fails.append(f"catastrophic regime {r.dimension}={r.regime}: {int(r.trades)} trades, t {r.t_stat:.2f}")
    if fails:
        return "FAIL", fails, gaps
    if o["trades"] < floor["min_oos_trades"]:
        gaps.append(f"only {o['trades']} stitched test trades (< {floor['min_oos_trades']})")
    if ev["n_folds_traded"] < floor["min_folds"]:
        gaps.append(f"only {ev['n_folds_traded']} folds traded (< {floor['min_folds']})")
    checks = [("oos t-stat", o["t_stat"], p["oos_t_stat_ge"]), ("oos profit factor", o["profit_factor"], p["oos_profit_factor_ge"]),
              ("deflated Sharpe", ev["dsr"], p["dsr_ge"]), ("min null percentile", min(ev["nulls"].values()) if ev["nulls"] else np.nan, p["null_pctile_ge"]),
              ("robustness", ev["robustness_frac"], p["robustness_frac_ge"]), ("folds positive", ev["folds_positive_frac"], p["folds_positive_frac_ge"])]
    for name, v, thr in checks:
        if not (v == v and v >= thr):
            gaps.append(f"{name} {v:.2f} below PASS bar {thr}" if v == v else f"{name} unavailable")
    if not ev["cost_stress"]["expectancy"] > p["cost_stress_expectancy_gt"]:
        gaps.append("not profitable under cost stress")
    if v5:
        g = kc["lucid"]["money_gate"]
        for prof in kc["lucid"]["profiles"]:
            r = ev.get("money_gate", {}).get(prof)
            if not r or r["ev_per_eval"] != r["ev_per_eval"]:
                gaps.append(f"{prof}: money gate could not be computed")
            elif r["ev_per_eval"] < g["ev_per_eval_ge"]:
                gaps.append(f"{prof}: expected ${r['ev_per_eval']:.0f} per eval (fee: {g.get('fee', 'list')}) at its best "
                            f"size ({r['size']} micros) - below the ${g['ev_per_eval_ge']:.0f} bar")
    elif v4:
        g = kc["lucid"]["eval_gate"]
        for prof in kc["lucid"]["profiles"]:
            r = ev.get("eval_gate", {}).get(prof)
            if not r or r["pass_rate"] != r["pass_rate"]:
                gaps.append(f"{prof}: eval gate could not be computed")
                continue
            if r["pass_rate"] < g["pass_rate_ge"]:
                gaps.append(f"{prof}: passes {r['pass_rate']:.0%} of {g['horizon_days']}-day evals at its best size "
                            f"({r['best_size']} micros) - below the {g['pass_rate_ge']:.0%} bar")
            if g.get("pass_ge_fail") and r["pass_rate"] < r["fail_rate"]:
                gaps.append(f"{prof}: more evals failed ({r['fail_rate']:.0%}) than passed ({r['pass_rate']:.0%})")
    return ("INCONCLUSIVE" if gaps else "PASS"), fails, gaps


# ------------------------------------------------------------------ main entry
def evaluate(fam: Family, m1_all: pd.DataFrame, d1_all: pd.DataFrame, symbol: str = "MNQ",
             vault_start: str | None = None, research_path: Path = prereg.RESEARCH, kill_path: Path = prereg.KILL,
             ledger_root: Path | None = None, prereg_root: Path = prereg.PREREG, runs_root: Path = RUNS,
             progress=print, ext_all: dict | None = None) -> dict:
    reg = prereg.ensure(fam, prereg_root, kill_path, research_path)
    rc, kc = reg["research_config"], reg["kill_criteria"]
    ledger.ensure_legacy(ledger_root)
    totals_before = ledger.totals(ledger_root)
    m1, _ = vault_mod.split_bars(m1_all, vault_start)          # the vault never reaches the search
    d1, _ = vault_mod.split_bars(d1_all, vault_start)
    days = pd.Index(sorted(set(trading_day(m1.index))))[1:-1]
    folds = make_folds(days, rc["walk_forward"])
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "_" + fam.key.replace("@", "_")
    em = ExecutionModel.load(symbol)
    missing = [n for n in fam.ext if n not in (ext_all or {})]
    if missing:
        raise ValueError(f"{fam.key} reads external daily series {missing}: fetch them first (data fetch --asset regime)")
    ext = {n: vault_mod.split_bars(ext_all[n], vault_start)[0] for n in fam.ext}   # vault cut applies to them too
    check_ext_coverage(ext, m1)
    ctx = Context(m1, d1, ext)
    prop_cfg = kc.get("prop_hard_constraints") or kc.get("lucid") or {}   # v2/v3 hard constraint | v4 eval gate
    base_qty = int(prop_cfg.get("contracts_micros", prop_cfg.get("base_contracts_micros", 1)))
    mkt = Market(m1, ExecConfig(qty=base_qty, flat_et=str(prop_cfg.get("flat_by_et", ExecConfig.flat_et))))
    prov = {"run_id": run_id, "family": fam.key, "spec_hash": reg["spec_hash"], "code_hash": provenance.code_hash(),
            "config_hashes": provenance.config_hashes(), "data_hash_m1": provenance.data_hash(m1),
            "data_hash_d1": provenance.data_hash(d1), "research_range": [str(days[0].date()), str(days[-1].date())] if len(days) else None,
            "vault_start": vault_start or vault_mod.config()["start"], "symbol": symbol, "git": provenance.git_state(),
            "environment": provenance.environment(), "execution": em.__dict__, "null_seed": rc["nulls"]["seed"]}
    if ext:
        prov["data_hash_ext"] = {n: provenance.data_hash(df) for n, df in ext.items()}
    if len(folds) < kc["evidence_floor"]["min_folds"]:
        ev = {"error": f"only {len(days)} research days -> {len(folds)} walk-forward folds (need {kc['evidence_floor']['min_folds']})"}
        rec = {"family": fam.key, "run_id": run_id, "verdict": "INCONCLUSIVE", "reasons": [ev["error"]]}
        ledger.append(ledger.VERDICTS, [rec], ledger_root)
        out = {"verdict": "INCONCLUSIVE", "reasons": [ev["error"]], "pass_gaps": [ev["error"]], "fail_reasons": [], "provenance": prov}
        d = runs_root / run_id
        d.mkdir(parents=True, exist_ok=True)
        (d / "manifest.json").write_text(json.dumps(prov, indent=2, default=str))
        (d / "verdict.json").write_text(json.dumps(out, indent=2, default=str))
        (d / "report.md").write_text(f"# {fam.key}: **INCONCLUSIVE**\n\n{ev['error']}\n")
        return out
    # ---- every variant, once, over the research period (each one is a trial)
    variants = fam.variants()
    trades, recs = {}, []
    for i, p in enumerate(variants):
        t = simulate_fast(mkt, fam.signals(ctx, p), em)
        trades[i] = t
        s = _stats(t)
        recs.append({"family": fam.key, "stage": "search", "run_id": run_id, "variant": i, "params": p,
                     "code_hash": prov["code_hash"], "data_hash": prov["data_hash_m1"], "trades": s["trades"],
                     "net": s["net"], "gross": s["gross"]})
        if (i + 1) % 200 == 0:
            progress(f"  {fam.key}: {i + 1}/{len(variants)} variants")
    ledger.append(ledger.TRIALS, recs, ledger_root)
    key = {json.dumps(p, sort_keys=True, default=str): i for i, p in enumerate(variants)}

    def run_params(p: dict, stage: str) -> pd.DataFrame:
        k = json.dumps(p, sort_keys=True, default=str)
        if k in key:
            return trades[key[k]]
        t = simulate_fast(mkt, fam.signals(ctx, p), em)   # off-grid (ablation) -> also a trial
        s = _stats(t)
        ledger.append(ledger.TRIALS, [{"family": fam.key, "stage": stage, "run_id": run_id, "params": p,
                                       "trades": s["trades"], "net": s["net"], "gross": s["gross"]}], ledger_root)
        key[k] = len(trades)
        trades[len(trades)] = t
        return t

    sel = rc["selection"]
    fold_rows, stitched, robust, ablate = [], [], [], {c: [] for c in fam.ablations}
    for f in folds:
        best, best_t = None, -np.inf
        for i in range(len(variants)):
            tr = trades_in(trades[i], f.train)
            if len(tr) >= sel["min_train_trades"]:
                tv = _t(tr.net_pnl)
                if tv == tv and tv > best_t:
                    best, best_t = i, tv
        row = {"fold": f.k, "train": f"{f.train[0].date()}..{f.train[-1].date()}", "test": f"{f.test[0].date()}..{f.test[-1].date()}"}
        if best is None:
            fold_rows.append({**row, "action": "stand aside (no variant with enough train trades)"})
            continue
        v = trades_in(trades[best], f.val)
        if len(v) < sel["min_val_trades"] or not v.net_pnl.mean() > 0:
            fold_rows.append({**row, "pick": variants[best], "train_t": best_t, "val_exp": float(v.net_pnl.mean()) if len(v) else np.nan,
                              "action": "stand aside (failed validation)"})
            continue
        te = trades_in(trades[best], f.test)
        stitched.append(te.assign(fold=f.k))
        fold_rows.append({**row, "pick": variants[best], "train_t": best_t, "val_exp": float(v.net_pnl.mean()),
                          "test_trades": len(te), "test_net": float(te.net_pnl.sum()), "action": "traded"})
        for nb in fam.neighbours(variants[best]):
            nt = trades_in(run_params(nb, "perturb"), f.test)
            robust.append(float(nt.net_pnl.mean()) if len(nt) else np.nan)
        for comp, override in fam.ablations.items():
            q = {**variants[best], **override}
            if q == variants[best]:
                continue
            ablate[comp].append(trades_in(run_params(q, "ablation"), f.test))
    oos = pd.concat(stitched) if stitched else trades[0].iloc[:0]
    test_days = pd.Index(sorted(set().union(*[set(f.test) for f in folds])))
    ev = {"folds": fold_rows, "n_folds": len(folds), "oos": _stats(oos)}
    traded = [r for r in fold_rows if r["action"] == "traded"]
    ev["n_folds_traded"] = len(traded)
    ev["folds_positive_frac"] = float(np.mean([r["test_net"] > 0 for r in traded])) if traded else np.nan
    # gross vs net + cost stress
    stress = em.apply(oos, mult=em.stress_multiplier) if len(oos) else oos
    ev["cost_stress"] = {"multiplier": em.stress_multiplier, "expectancy": float(stress.net_pnl.mean()) if len(stress) else 0.0}
    # nulls
    reps, seed = rc["nulls"]["reps"], rc["nulls"]["seed"]
    ev["nulls"] = {}
    if len(oos):
        for kind in fam.nulls:           # a day-hold family declares no time_shift (moving an 18:00 entry proves nothing)
            base = _null_runs(kind, oos, test_days, mkt, em, reps, seed + zlib.crc32(kind.encode()) % 1000)
            base = base[np.isfinite(base)]
            ev["nulls"][kind] = float((base < oos.net_pnl.mean()).mean()) if len(base) else np.nan
    rv = np.array([x for x in robust if x == x])
    ev["robustness_frac"] = float((rv > 0).mean()) if len(rv) else np.nan
    ev["ablations"] = {}
    for comp, parts in ablate.items():
        if not parts:
            ev["ablations"][comp] = {"used": False}
            continue
        a = pd.concat(parts)
        ev["ablations"][comp] = {"used": True, "folds": len(parts), "trades": len(a),
                                 "expectancy_without": float(a.net_pnl.mean()) if len(a) else np.nan,
                                 "expectancy_with": ev["oos"]["expectancy"]}
    ev["regimes"] = regime_table(oos, ctx)
    # Lucid: v2/v3 = consecutive evals over the whole stitched test, any breach = FAIL. v4 = a breach fails that eval
    # only; the strategy must reach the eval pass-rate gate at its best size (days of TRADED folds only).
    ev["prop"], ev["eval_gate"], ev["kill_criteria_version"] = {}, {}, kc.get("version")
    if prop_cfg:
        dt = farm.day_table(oos, test_days) if len(oos) else pd.DataFrame({"pnl": 0.0, "low": 0.0}, index=test_days)
        traded_days = pd.Index(sorted(set().union(*[set(f.test) for f in folds
                                                     if any(r["fold"] == f.k and r["action"] == "traded" for r in fold_rows)])))
        ev["prop_readout"] = {}
        for prof in prop_cfg["profiles"]:
            rules = farm.load_rules(prof)
            ev["prop"][prof] = farm.hard_constraint(dt, rules, base_qty)
            if "eval_gate" in prop_cfg:
                ev["eval_gate"][prof] = farm.eval_gate(dt.loc[dt.index.isin(traded_days)], rules, **prop_cfg["eval_gate"])
            if "money_gate" in prop_cfg:                                   # v5: expected $ per eval (the verdict)
                ev.setdefault("money_gate", {})[prof] = economics.money_gate(
                    dt.loc[dt.index.isin(traded_days)], prof, **prop_cfg["money_gate"])
            roll = farm.summarize(farm.rolling(dt, rules, step=5))        # information only, not in the verdict
            ev["prop_readout"][prof] = {**farm.sequential(dt, rules),
                                        "rolling_pass_rate": roll["pass_rate"], "rolling_fail_rate": roll["fail_rate"],
                                        "rolling_median_days_to_pass": roll["median_days_to_pass"]}
    # multiple testing: DSR vs every family-level evaluation ever run (this one included)
    n_evals = totals_before["family_evaluations"] + 1
    dp = metrics.daily_pnl(oos, test_days)
    ev["dsr"] = metrics.deflated_sharpe(dp, n_evals) if len(oos) else np.nan
    ev["n_family_evaluations"] = n_evals
    ev["ledger_totals_before_run"] = totals_before
    perf = pd.DataFrame({i: metrics.daily_pnl(trades[i], days) for i in range(len(variants))})
    ev["pbo_full_grid"] = metrics.pbo_cscv(perf) if len(variants) > 1 else np.nan
    v, fails, gaps = verdict(ev, kc)
    ev.update({"verdict": v, "fail_reasons": fails, "pass_gaps": gaps, "provenance": prov})
    ledger.append(ledger.VERDICTS, [{"family": fam.key, "run_id": run_id, "verdict": v, "reasons": fails or gaps,
                                     "oos": ev["oos"], "code_hash": prov["code_hash"], "data_hash": prov["data_hash_m1"],
                                     **({"data_hash_ext": prov["data_hash_ext"]} if ext else {})}], ledger_root)
    save(ev, oos, fam, runs_root)
    return ev


# ------------------------------------------------------------------ outputs
def _f(x, pct=False):
    if isinstance(x, (float, np.floating)):
        return "n/a" if x != x else (f"{x:.0%}" if pct else f"{x:,.2f}")
    return str(x)


def report(ev: dict, fam: Family) -> str:
    o, pv = ev["oos"], ev["provenance"]
    L = [f"# {fam.key}: **{ev['verdict']}**", "", f"_Run {pv['run_id']} | code {pv['code_hash']} | data {pv['data_hash_m1']} | "
         f"research {pv['research_range']} | vault from {pv['vault_start']}_", "", "## Hypothesis", fam.hypothesis, ""]
    if ev["fail_reasons"]:
        L += ["## Why it FAILED"] + [f"- {r}" for r in ev["fail_reasons"]] + [""]
    if ev["pass_gaps"]:
        L += ["## Why it did not PASS"] + [f"- {r}" for r in ev["pass_gaps"]] + [""]
    L += ["## Stitched walk-forward TEST (the only evidence that counts)",
          f"- trades {o['trades']} | win rate {_f(o.get('win_rate', np.nan), True)} | expectancy ${_f(o['expectancy'])} | t {_f(o['t_stat'])} | PF {_f(o['profit_factor'])}",
          f"- gross ${_f(o['gross'])} | costs ${_f(o.get('costs', 0.0))} | NET ${_f(o['net'])}",
          f"- cost stress x{ev['cost_stress']['multiplier']}: ${_f(ev['cost_stress']['expectancy'])}/trade",
          f"- folds: {ev['n_folds']} total, {ev['n_folds_traded']} traded, {_f(ev['folds_positive_frac'], True)} of traded profitable", "",
          ("## Back-to-back evals at 1 micro (INFORMATION under kill criteria v4 - a breach fails that eval only)"
           if ev.get("kill_criteria_version", 0) and ev["kill_criteria_version"] >= 4 else
           "## Prop-firm hard constraints (consecutive evals over the whole test; any breach = FAIL)")] + [
          f"- {k}: {'BREACHED ' + str(r['breach_reason']) + ' on ' + str(r['breach_day']) if r['breached'] else 'no breach'}"
          f" | evals passed {r['evals_passed']} of {r['evals_started']} started"
          + (f" | median days to pass {float(np.median(r['days_to_pass'])):.0f}" if r['days_to_pass'] else "")
          for k, r in ev.get("prop", {}).items()] + ["",
          "## Eval readout (INFORMATION ONLY - economics; the verdict uses the hard constraint above)"] + [
          f"- {k}: buying one eval after another through the test: {r['passed']} passed, {r['failed']} failed"
          + (f" (median {r['median_days_to_pass']:.0f} trading days to pass)" if r['median_days_to_pass'] else "")
          + f" | starting on every 5th test day: pass {_f(r['rolling_pass_rate'], True)} (median"
          f" {_f(r['rolling_median_days_to_pass'])} trading days), fail {_f(r['rolling_fail_rate'], True)}"
          for k, r in ev.get("prop_readout", {}).items()] + ([""] + [
          "## Lucid eval gate: evals started every few test days, each must pass within the horizon (verdict under v4, information under v5)"] + [
          f"- {k}: best size {g['best_size']} micros -> pass {_f(g['pass_rate'], True)}, fail {_f(g['fail_rate'], True)}"
          + (f", median {g['median_days_to_pass']:.0f} trading days to pass" if g.get('median_days_to_pass') else "")
          + f" ({g.get('evals', 0)} evals)" for k, g in ev.get("eval_gate", {}).items()]
          if ev.get("eval_gate") else []) + ([""] + [
          "## Lucid money gate (v5, the verdict): expected $ per eval bought, bootstrapping the test days"] + [
          f"- {k}: best size {g['size']} micros ({g['policy']} payouts) -> expected ${_f(g['ev_per_eval'])} per eval "
          f"(fee {g.get('fee', 'list')}), pass {_f(g['p_pass'], True)}" for k, g in ev.get("money_gate", {}).items()]
          if ev.get("money_gate") else []) + ["",
          "## Null tests (share of random alternatives beaten)"] + [f"- {k}: {_f(v, True)}" for k, v in ev["nulls"].items()]
    L += ["", "## Robustness and multiple testing",
          f"- one-step parameter perturbations profitable in test: {_f(ev['robustness_frac'], True)}",
          f"- deflated Sharpe vs {ev['n_family_evaluations']} family evaluations ever run: {_f(ev['dsr'])}",
          f"- PBO over the full grid (research period): {_f(ev['pbo_full_grid'])}",
          f"- ledger before this run: {ev['ledger_totals_before_run']['trials_total']} trials, {ev['ledger_totals_before_run']['family_evaluations']} family evaluations", "",
          "## Ablations (component removed -> test expectancy)"]
    L += [(f"- without {k}: ${_f(v['expectancy_without'])}/trade ({v['trades']} trades, {v['folds']} folds) vs ${_f(v['expectancy_with'])} with it"
           if v.get("used") else f"- {k}: not used by the selected variants (nothing to remove)") for k, v in ev["ablations"].items()] or ["- none defined"]
    L += ["", "## Regimes (stitched test)"]
    if len(ev["regimes"]):
        L += ["| dimension | regime | trades | $/trade | t | PF |", "|---|---|---|---|---|---|"]
        L += [f"| {r.dimension} | {r.regime} | {r.trades} | {_f(r.expectancy)} | {_f(r.t_stat)} | {_f(r.profit_factor)} |" for r in ev["regimes"].itertuples()]
    L += ["", "## Walk-forward folds", "| fold | train | test | action | pick | train t | val $/trade | test trades | test net |", "|---|---|---|---|---|---|---|---|---|"]
    for r in ev["folds"]:
        L.append(f"| {r['fold']} | {r['train']} | {r['test']} | {r['action']} | `{json.dumps(r.get('pick', ''), default=str)}` | "
                 f"{_f(r.get('train_t', np.nan))} | {_f(r.get('val_exp', np.nan))} | {r.get('test_trades', '')} | {_f(r.get('test_net', np.nan))} |")
    return "\n".join(L) + "\n"


def save(ev: dict, oos: pd.DataFrame, fam: Family, runs_root: Path) -> Path:
    d = runs_root / ev["provenance"]["run_id"]
    d.mkdir(parents=True, exist_ok=True)
    (d / "report.md").write_text(report(ev, fam))
    out = {k: v for k, v in ev.items() if k != "regimes"}
    out["regimes"] = ev["regimes"].to_dict("records") if len(ev["regimes"]) else []
    (d / "verdict.json").write_text(json.dumps(out, indent=2, default=str))
    (d / "manifest.json").write_text(json.dumps(ev["provenance"], indent=2, default=str))
    oos.to_csv(d / "oos_trades.csv", index=False)
    return d

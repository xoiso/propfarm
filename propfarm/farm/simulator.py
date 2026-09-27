"""Prop-firm evaluation simulator (LucidFlex-style rules; see config/firms.yaml).

Works on a per-day table (P&L and worst intraday point) so the same logic serves:
  - rolling starts over real history (start the eval on every day in the sample), and
  - Monte Carlo (bootstrap whole days, which keeps each day's intraday path intact).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from ..data.sessions import trading_day

CFG = Path(__file__).resolve().parents[2] / "config" / "firms.yaml"


def load_rules(name: str = "lucid_50k_flex") -> dict:
    return yaml.safe_load(CFG.read_text())[name]


def day_table(trades: pd.DataFrame, days: pd.Index) -> pd.DataFrame:
    """Per trading day: pnl (net) and low (worst point vs. that morning's balance, incl. open-trade drawdown)."""
    rows = {d: (0.0, 0.0) for d in days}
    if not trades.empty:
        t = trades.sort_values("entry_time")
        tdays = trading_day(pd.DatetimeIndex(t["exit_time"]))
        for d, g in t.groupby(tdays, sort=False):
            cum, low = 0.0, 0.0
            for pnl, mae in zip(g["net_pnl"], g["mae_usd"]):
                low = min(low, cum - mae)
                cum += pnl
                low = min(low, cum)
            rows[d] = (cum, low)
    out = pd.DataFrame.from_dict(rows, orient="index", columns=["pnl", "low"]).sort_index()
    return out.loc[out.index.isin(days)]


@dataclass
class EvalResult:
    status: str        # PASSED | FAILED | INCOMPLETE
    days: int          # trading days used
    reason: str
    profit: float


def run_eval(pnl: np.ndarray, low: np.ndarray, rules: dict) -> EvalResult:
    """One evaluation over a sequence of days. `low` = worst intraday point vs. that morning's balance.
    - max loss floor trails the highest END-OF-DAY balance, is checked against intraday equity, and locks once an
      EOD balance reaches `lock_trigger` (at `lock_level`, or where it stands if lock_level is null)
    - daily loss limit (soft): the day is flattened at -DLL and trading stops for the session; not a failure
    - consistency (if set): can't pass until the best day <= consistency x total profit"""
    start = rules["start_balance"]
    bal, floor, locked = start, start - rules["max_loss"], False
    best_day = 0.0
    dll = rules.get("daily_loss_limit")
    cons = rules.get("consistency")
    for i, (p, lo) in enumerate(zip(pnl, low)):
        eff_low = max(lo, -dll) if dll is not None else lo       # the DLL lockout stops the day's slide
        if bal + eff_low <= floor:
            return EvalResult("FAILED", i + 1, "max loss hit intraday", bal + eff_low - start)
        if dll is not None and lo <= -dll:
            p = -dll                                              # flattened at the limit, no recovery that day
        bal += p
        best_day = max(best_day, p)
        if bal <= floor:
            return EvalResult("FAILED", i + 1, "max loss hit at close", bal - start)
        if not locked:
            if bal >= rules["lock_trigger"]:
                lvl = rules.get("lock_level")
                floor, locked = (max(floor, bal - rules["max_loss"]) if lvl is None else lvl), True
            else:
                floor = max(floor, bal - rules["max_loss"])
        profit = bal - start
        if profit >= rules["profit_target"] and (cons is None or best_day <= cons * profit):
            return EvalResult("PASSED", i + 1, "target met" + ("" if cons is None else " + consistency"), profit)
    return EvalResult("INCOMPLETE", len(pnl), "ran out of data", bal - start)


def hard_constraint(days_df: pd.DataFrame, rules: dict, contracts_micros: int = 1) -> dict:
    """Run consecutive evaluations back-to-back over the whole period (a new eval starts the day after a pass).
    Any max-loss breach anywhere = breached. Also checks the contract limit."""
    out = {"breached": False, "evals_passed": 0, "evals_started": 0, "breach_day": None, "breach_reason": None,
           "contracts_ok": contracts_micros <= rules["max_contracts"]["micros"], "days_to_pass": []}
    if not out["contracts_ok"]:
        out.update(breached=True, breach_reason=f"{contracts_micros} micros exceeds limit {rules['max_contracts']['micros']}")
        return out
    p, lo, idx = days_df["pnl"].to_numpy(), days_df["low"].to_numpy(), days_df.index
    i = 0
    while i < len(p):
        out["evals_started"] += 1
        r = run_eval(p[i:], lo[i:], rules)
        if r.status == "FAILED":
            out.update(breached=True, breach_day=str(pd.Timestamp(idx[i + r.days - 1]).date()),
                       breach_reason=f"{r.reason} in eval #{out['evals_started']}")
            return out
        if r.status == "PASSED":
            out["evals_passed"] += 1
            out["days_to_pass"].append(r.days)
        i += r.days
    return out


def sequential(days_df: pd.DataFrame, rules: dict) -> dict:
    """Back-to-back evals over the whole period, starting a fresh eval the day after each pass OR fail - what an
    operator buying one eval after another would have experienced. INFORMATION ONLY (economics): the verdict uses
    hard_constraint, where any breach = FAIL."""
    p, lo = days_df["pnl"].to_numpy(), days_df["low"].to_numpy()
    i, passed, failed = 0, [], []
    while i < len(p):
        r = run_eval(p[i:], lo[i:], rules)
        if r.status == "INCOMPLETE":
            break
        (passed if r.status == "PASSED" else failed).append(r.days)
        i += r.days
    return {"passed": len(passed), "failed": len(failed),
            "median_days_to_pass": float(np.median(passed)) if passed else None,
            "median_days_to_fail": float(np.median(failed)) if failed else None}


def eval_gate(days_df: pd.DataFrame, rules: dict, sizes_micros, horizon_days: int = 60, start_every_days: int = 5,
              concurrent: int = 1, **_) -> dict:
    """Kill criteria v4: an eval started on every `start_every_days`-th day, each given `horizon_days` trading days,
    at each size. The backtest trades 1 micro and costs are per contract, so size k scales daily P&L and intraday
    lows exactly by k. `concurrent` = positions that can be open at once (a basket of n strategies holds up to n x k
    micros); sizes whose k x concurrent exceeds the account's micro limit are not allowed. Returns the best size
    (highest pass rate; smaller size on ties) and the per-size table."""
    maxm = rules["max_contracts"]["micros"]
    p1, lo1 = days_df["pnl"].to_numpy(float), days_df["low"].to_numpy(float)
    starts = range(0, max(len(p1) - horizon_days + 1, 0), start_every_days)
    by = {}
    for k in sizes_micros:
        if k * max(int(concurrent), 1) > maxm:
            continue
        res = [run_eval(k * p1[i:i + horizon_days], k * lo1[i:i + horizon_days], rules) for i in starts]
        st = np.array([r.status for r in res]) if res else np.array([])
        dp = [r.days for r in res if r.status == "PASSED"]
        by[int(k)] = {"evals": len(res), "pass_rate": float((st == "PASSED").mean()) if len(st) else float("nan"),
                      "fail_rate": float((st == "FAILED").mean()) if len(st) else float("nan"),
                      "median_days_to_pass": float(np.median(dp)) if dp else None}
    ok = {k: v for k, v in by.items() if v["pass_rate"] == v["pass_rate"]}
    if not ok:
        return {"best_size": None, "evals": 0, "pass_rate": float("nan"), "fail_rate": float("nan"),
                "median_days_to_pass": None, "by_size": by}
    best = max(ok, key=lambda k: (ok[k]["pass_rate"], -k))
    return {"best_size": best, **ok[best], "by_size": by}


def rolling(days_df: pd.DataFrame, rules: dict, step: int = 1) -> pd.DataFrame:
    """Start a fresh eval on every `step`-th day of real history."""
    p, lo = days_df["pnl"].to_numpy(), days_df["low"].to_numpy()
    res = [run_eval(p[i:], lo[i:], rules) for i in range(0, len(p), step)]
    return pd.DataFrame([r.__dict__ for r in res], index=days_df.index[::step])


def monte_carlo(days_df: pd.DataFrame, rules: dict, n: int = 5000, horizon: int = 120, seed: int = 0) -> pd.DataFrame:
    """Bootstrap whole trading days (with replacement) into `n` hypothetical evals of up to `horizon` days."""
    rng = np.random.default_rng(seed)
    p, lo = days_df["pnl"].to_numpy(), days_df["low"].to_numpy()
    res = []
    for _ in range(n):
        k = rng.integers(0, len(p), horizon)
        res.append(run_eval(p[k], lo[k], rules).__dict__)
    return pd.DataFrame(res)


def summarize(results: pd.DataFrame) -> dict:
    done = results[results.status != "INCOMPLETE"]
    passed = results[results.status == "PASSED"]
    return {
        "evals": len(results),
        "pass_rate": len(passed) / len(results) if len(results) else np.nan,
        "fail_rate": (results.status == "FAILED").mean() if len(results) else np.nan,
        "incomplete_rate": (results.status == "INCOMPLETE").mean() if len(results) else np.nan,
        "pass_rate_of_finished": len(passed) / len(done) if len(done) else np.nan,
        "median_days_to_pass": float(passed.days.median()) if len(passed) else np.nan,
    }

"""Account economics: money in vs. money out, per eval bought. Eval phase -> (if passed) funded phase with
payout rules -> until the account blows or the horizon ends. Days are bootstrapped from a strategy's day table
(whole days, so intraday drawdown paths stay intact).

Reports expected payout income per eval and the BREAK-EVEN eval fee: if Lucid charges more than that per
attempt (eval + activation), buying evals for this strategy loses money on average.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .simulator import run_eval


def run_funded(pnl: np.ndarray, low: np.ndarray, r: dict) -> tuple[float, int, bool]:
    """Returns (gross payouts paid to trader, number of payouts, blown?)."""
    start = r["start_balance"]
    bal, floor, locked = start, start - r["max_loss"], False
    q_days, paid, n_pay = 0, 0.0, 0
    for p, lo in zip(pnl, low):
        if bal + lo <= floor:
            return paid, n_pay, True
        bal += p
        if bal <= floor:
            return paid, n_pay, True
        if not locked:
            if bal >= r["lock_trigger"]:
                floor, locked = r["lock_level"], True
            else:
                floor = max(floor, bal - r["max_loss"])
        if p >= r["payout_min_day_profit"]:
            q_days += 1
        profit = bal - start
        if q_days >= r["payout_min_days"] and profit > 0:
            amt = min(r["payout_frac"] * profit, r["payout_max"])
            if amt >= r["payout_min_request"]:
                bal -= amt
                paid += amt * r["profit_split"]
                n_pay += 1
                q_days = 0
                floor, locked = r["lock_level"], True   # payout resets the loss floor to the locked level
    return paid, n_pay, False


def simulate(days_df: pd.DataFrame, eval_rules: dict, funded_rules: dict, n: int = 5000, eval_horizon: int = 120,
             funded_horizon: int = 250, seed: int = 0) -> dict:
    rng = np.random.default_rng(seed)
    p, lo = days_df["pnl"].to_numpy(), days_df["low"].to_numpy()
    passed = 0
    income, pays, blown = [], [], 0
    for _ in range(n):
        k = rng.integers(0, len(p), eval_horizon)
        ev = run_eval(p[k], lo[k], eval_rules)
        if ev.status != "PASSED":
            income.append(0.0)
            continue
        passed += 1
        k2 = rng.integers(0, len(p), funded_horizon)
        paid, npay, b = run_funded(p[k2], lo[k2], funded_rules)
        income.append(paid)
        pays.append(npay)
        blown += int(b)
    inc = np.array(income)
    return {
        "evals": n,
        "pass_rate": passed / n,
        "expected_income_per_eval": float(inc.mean()),
        "breakeven_fee_per_eval": float(inc.mean()),
        "p_any_payout": float((inc > 0).mean()),
        "funded_blow_rate": blown / passed if passed else np.nan,
        "median_payouts_if_funded": float(np.median(pays)) if pays else 0.0,
    }

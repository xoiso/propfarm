"""Money model of the LucidPro funnel: buy an eval -> pass or fail -> funded account -> payouts (90/10) -> stop.

Question it answers: for a strategy whose daily P&L at the chosen size has mean mu and sd sigma, what does ONE
eval purchase return in expectation, net of the fee? Vectorised Monte Carlo over many independent attempts.

Rules: config/firms.yaml lucid_pro_50k (+ _owner variant) for the eval, lucid_pro_50k_funded for the funded stage.
Daily path: P&L ~ mu + sigma * z (normal or Student-t with the same sd); the intraday low is the minimum of a Brownian
bridge from 0 to that day's P&L (conservative: real strategies are flat for part of the day). The daily loss limit
floors a day at -DLL. After the last allowed payout the account is valued at $0 (live stage not modelled).
"""
from __future__ import annotations

import numpy as np

from .simulator import load_rules


def normal_days(mu: float, sd: float, tails="normal"):
    """Sampler of synthetic days: P&L ~ mu + sd*z; intraday low = min of a Brownian bridge 0 -> P&L."""
    return lambda rng, n: _day(rng, n, mu, sd, tails)


def bootstrap_days(days_df, size: float = 1.0):
    """Sampler that draws whole recorded days (pnl, low per 1 micro) with replacement, scaled to `size` micros."""
    p, lo = days_df["pnl"].to_numpy(float) * size, days_df["low"].to_numpy(float) * size

    def draw(rng, n):
        k = rng.integers(0, len(p), n)
        return p[k], lo[k]
    return draw


def _day(rng, n, mu, sd, tails):
    if tails == "normal":
        z = rng.standard_normal(n)
    else:                                   # Student-t, df=tails, rescaled to unit variance
        df = float(tails)
        z = rng.standard_t(df, n) / np.sqrt(df / (df - 2))
    p = mu + sd * z
    u = rng.random(n)
    low = (p - np.sqrt(p * p - 2 * sd * sd * np.log(u))) / 2      # min of a Brownian bridge 0 -> p
    return p, np.minimum(low, np.minimum(p, 0.0))


def _step_mll(bal, floor, locked, p, low, r, active):
    """One day of MLL / DLL mechanics for the `active` rows. Returns (bal, floor, locked, failed_mask, p_used)."""
    dll = r.get("daily_loss_limit")
    eff = np.maximum(low, -dll) if dll is not None else low
    fail = active & (bal + eff <= floor)
    if dll is not None:
        p = np.where(low <= -dll, -dll, p)
    live = active & ~fail
    bal = np.where(live, bal + p, bal)
    fail |= live & (bal <= floor)
    live &= ~fail
    trig = live & ~locked & (bal >= r["lock_trigger"])
    lvl = r.get("lock_level")
    floor = np.where(trig, (lvl if lvl is not None else bal - r["max_loss"]), floor)
    locked = locked | trig
    trail = live & ~locked
    floor = np.where(trail, np.maximum(floor, bal - r["max_loss"]), floor)
    return bal, floor, locked, fail, p


def funnel(mu: float = 0.0, sd: float = 0.0, n: int = 20000, eval_rules: str = "lucid_pro_50k",
           funded_rules: str = "lucid_pro_50k_funded", eval_days: int = 250, funded_days: int = 500,
           tails="normal", seed: int = 0, sampler=None, payout_at: str = "asap") -> dict:
    """sampler(rng, n) -> (pnl, low) per day; default = normal_days(mu, sd, tails).
    payout_at: 'asap' = request as soon as eligible (>= $500 above the buffer); 'cap' = wait until the room above the
    buffer reaches that payout's cap (fewer, bigger payouts - better when only 5 payouts are allowed and the edge is
    real; riskier otherwise)."""
    rng = np.random.default_rng(seed)
    draw = sampler or normal_days(mu, sd, tails)
    er, fr = load_rules(eval_rules), load_rules(funded_rules)
    # ---- evaluation (no time limit in LucidPro; capped at eval_days, unfinished = not passed)
    s0 = er["start_balance"]
    bal = np.full(n, float(s0)); floor = bal - er["max_loss"]; locked = np.zeros(n, bool)
    best = np.zeros(n); status = np.zeros(n, int); edays = np.zeros(n, int)
    cons = er.get("consistency")
    for _ in range(eval_days):
        act = status == 0
        if not act.any():
            break
        p, low = draw(rng, n)
        bal, floor, locked, fail, p = _step_mll(bal, floor, locked, p, low, er, act)
        edays += act
        status[fail] = -1
        ok = act & ~fail
        best = np.where(ok, np.maximum(best, p), best)
        prof = bal - s0
        passed = ok & (prof >= er["profit_target"]) & ((best <= cons * prof) if cons is not None else True)
        status[passed] = 1
    won = status == 1
    # ---- funded stage for the passed attempts
    m = int(won.sum())
    paid = np.zeros(n)
    npay = np.zeros(n, int)
    fdays = np.zeros(n, int)
    if m:
        s0 = fr["start_balance"]
        b = np.full(m, float(s0)); fl = b - fr["max_loss"]; lk = np.zeros(m, bool)
        alive = np.ones(m, bool); cyc_start = b.copy(); cyc_days = np.zeros(m, int); cyc_best = np.zeros(m)
        got = np.zeros(m); k = np.zeros(m, int); fd = np.zeros(m, int)
        caps = np.array(fr["payout_caps"], float)
        for _ in range(funded_days):
            act = alive & (k < len(caps))
            if not act.any():
                break
            p, low = draw(rng, m)
            b, fl, lk, fail, p = _step_mll(b, fl, lk, p, low, fr, act)
            fd += act
            alive &= ~fail
            ok = act & ~fail
            cyc_days += ok
            cyc_best = np.where(ok, np.maximum(cyc_best, p), cyc_best)
            cp = b - cyc_start
            room = b - fr["buffer"]
            need = fr["min_request"] if payout_at == "asap" else caps[np.clip(k, 0, len(caps) - 1)]
            elig = (ok & (cyc_days >= fr["cycle_min_days"]) & (cp >= fr["cycle_min_profit"])
                    & (cyc_best <= fr["consistency"] * cp) & (room >= need))
            amt = np.where(elig, np.minimum(caps[np.clip(k, 0, len(caps) - 1)], room), 0.0)
            b -= amt
            got += amt * fr["profit_split"]
            k += elig
            cyc_start = np.where(elig, b, cyc_start)
            cyc_days = np.where(elig, 0, cyc_days)
            cyc_best = np.where(elig, 0.0, cyc_best)
        paid[won], npay[won], fdays[won] = got, k, fd
    fee, fee_d = fr["eval_fee"], fr["eval_fee_discounted"]
    return {"mu": mu, "sd": sd, "annual_sharpe": float(mu / sd * np.sqrt(252)) if sd > 0 else float("nan"),
            "fee": fee, "fee_discounted": fee_d,
            "p_pass": float(won.mean()), "p_fail": float((status == -1).mean()),
            "median_eval_days": float(np.median(edays[won])) if m else None,
            "payout_to_trader_if_funded": float(paid[won].mean()) if m else 0.0,
            "payouts_if_funded": float(npay[won].mean()) if m else 0.0,
            "p_any_payout_if_funded": float((npay[won] > 0).mean()) if m else 0.0,
            "ev_per_eval": float(paid.mean() - fee), "ev_per_eval_discounted": float(paid.mean() - fee_d),
            "days_per_attempt": float((edays + fdays).mean())}


def money_gate(days_df, eval_rules: str, sizes_micros, concurrent: int = 1, funded_rules: str = "lucid_pro_50k_funded",
               fee: str = "list", sims: int = 10000, seed: int = 7, **_) -> dict:
    """Kill criteria v5: expected $ per eval purchased, bootstrapping the strategy's OWN days (pnl, low per 1 micro),
    at the best legal size and payout policy. Sizes whose k x concurrent exceeds the account's micro limit are not
    allowed (a basket of n strategies can hold n x k micros at once)."""
    maxm = load_rules(eval_rules)["max_contracts"]["micros"]
    key = "ev_per_eval" if fee == "list" else "ev_per_eval_discounted"
    best, by = None, {}
    for k in sizes_micros:
        if k * max(int(concurrent), 1) > maxm:
            continue
        for pol in ("asap", "cap"):
            r = funnel(n=sims, seed=seed, eval_rules=eval_rules, funded_rules=funded_rules,
                       sampler=bootstrap_days(days_df, k), payout_at=pol)
            by[f"{k}/{pol}"] = round(r[key], 2)
            if best is None or r[key] > best[1][key]:
                best = ((k, pol), r)
    if best is None or len(days_df) == 0:
        return {"size": None, "policy": None, "ev_per_eval": float("nan"), "p_pass": float("nan"), "by_size": by}
    (k, pol), r = best
    return {"size": int(k), "policy": pol, "ev_per_eval": float(r[key]), "fee": fee, "p_pass": r["p_pass"],
            "payout_to_trader_if_funded": r["payout_to_trader_if_funded"], "days_per_attempt": r["days_per_attempt"],
            "by_size": by}

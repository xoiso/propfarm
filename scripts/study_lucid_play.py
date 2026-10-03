"""How to play the Lucid game (lucid_play@v1). Runs exactly results/studies/lucid_play/protocol.md (refuses if changed).

Real MNQX 1-minute paths 09:30 -> 16:44 ET (2011-01 .. 2025-08, re-scaled to NQ 30,590). One trade per day at the
09:30 open: either a plain 1-micro hold (G) or a bracket (take-profit limit / stop) sized from the account state.
ZERO-EDGE mode = fair coin direction; DRIFT mode = always long. Eval and funded stages simulated with the LucidPro 50K
rules (config/firms.yaml); stationary block bootstrap of days; EV per eval = P(pass) x E[payout to trader] - fee.

    python scripts/study_lucid_play.py      -> results/studies/lucid_play/result.json
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from numba import njit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from propfarm.data.sessions import trading_day  # noqa: E402
from propfarm.farm.simulator import load_rules  # noqa: E402
from propfarm.lab import ledger  # noqa: E402
from propfarm.lab.data import load_research  # noqa: E402
from propfarm.lab.provenance import code_hash, sha, text_bytes  # noqa: E402
from propfarm.strategies.rebalance import nyse_open  # noqa: E402

OUT = ROOT / "results" / "studies" / "lucid_play"
PROTOCOL = OUT / "protocol.md"
FAM = "lucid_play@v1"
REF = 30590.0
TICK, PV = 0.25, 2.0                       # MNQ
COST = 2 * 0.85 + 0.5 * TICK * PV          # per micro per round trip: commissions + half a tick on entry
M = 434                                    # minutes 09:30 .. 16:43; exit at the 16:44 open
SIMS, BLOCK = 20000, 20
SEL = ("2011-01-01", "2018-12-31")
VAL = ("2019-01-01", "2025-08-31")


def frozen_hash() -> str:
    recs = [r for r in ledger.read(ledger.TRIALS) if r.get("family") == FAM]
    h = sha(text_bytes(PROTOCOL))
    if not recs or h != recs[0]["protocol_sha256"]:
        raise SystemExit("protocol.md missing from the ledger or changed after it was frozen - refusing to run")
    return h


# ------------------------------------------------------------------------------------------ day paths
def build_paths():
    m1, _ = load_research("MNQX")
    td = pd.DatetimeIndex(trading_day(m1.index))
    local = m1.index.tz_convert("America/New_York").tz_localize(None)
    mins = (local.hour * 60 + local.minute).to_numpy() - (9 * 60 + 30)
    keep = (mins >= 0) & (mins <= M) & (td >= pd.Timestamp("2011-01-01"))
    b = m1[keep]
    tdk = td[keep]
    mk = mins[keep]
    days = pd.DatetimeIndex(sorted(set(tdk)))
    days = days[nyse_open(days)]
    pos = {d: i for i, d in enumerate(days)}
    N = len(days)
    H = np.full((N, M), np.nan)
    L = np.full((N, M), np.nan)
    O = np.full((N, M), np.nan)
    ex = np.full(N, np.nan)
    exm = np.full(N, M, np.int64)
    ent = np.full(N, np.nan)
    real = np.full(N, np.nan)
    o, h, l, c, a = (b[k].to_numpy(float) for k in ("open", "high", "low", "close", "adj"))
    di = np.array([pos.get(d, -1) for d in tdk])
    for j in range(len(b)):
        i = di[j]
        if i < 0:
            continue
        m = mk[j]
        if m == 0:
            ent[i] = o[j]
            real[i] = o[j] - a[j]
        if m < M:
            H[i, m], L[i, m], O[i, m] = h[j], l[j], o[j]
        else:
            ex[i] = o[j]                                   # the 16:44 bar's open
    ok = np.isfinite(ent)
    H, L, O, ex, exm, ent, real, days = H[ok], L[ok], O[ok], ex[ok], exm[ok], ent[ok], real[ok], days[ok]
    for i in range(len(days)):                              # fill gaps; early closes exit at the last bar's close
        last = np.flatnonzero(np.isfinite(H[i]))
        lastm = last[-1]
        if not np.isfinite(ex[i]):
            exm[i] = lastm + 1
            ex[i] = np.nan
        for m in range(1, M):
            if not np.isfinite(H[i, m]):
                prev = O[i, m - 1] if np.isfinite(O[i, m - 1]) else ent[i]
                H[i, m] = L[i, m] = O[i, m] = prev
    s = (REF / real)[:, None]
    Hr, Lr, Or = (H - ent[:, None]) * s, (L - ent[:, None]) * s, (O - ent[:, None]) * s
    exr = np.empty(len(days))
    for i in range(len(days)):
        if np.isfinite(ex[i]):
            exr[i] = (ex[i] - ent[i]) * s[i, 0]
        else:                                               # early close: last bar's close ~ its low/high midpoint
            k = exm[i] - 1
            exr[i] = 0.5 * (Hr[i, k] + Lr[i, k])
    cmaxH = np.maximum.accumulate(Hr, axis=1)
    cminL = np.minimum.accumulate(Lr, axis=1)
    return days, Or, cmaxH, cminL, exm, exr


@njit(cache=True)
def first_ge(a, x, n):
    lo, hi = 0, n
    while lo < hi:
        mid = (lo + hi) // 2
        if a[mid] >= x:
            hi = mid
        else:
            lo = mid + 1
    return lo


@njit(cache=True)
def first_le(a, x, n):
    lo, hi = 0, n
    while lo < hi:
        mid = (lo + hi) // 2
        if a[mid] <= x:
            hi = mid
        else:
            lo = mid + 1
    return lo


@njit(cache=True)
def day_pnl(d, dirn, n, bracket, tp_pts, sl_pts, Or, cmaxH, cminL, exm, exr):
    """(net $, worst intraday $ vs the morning balance) of one day's trade."""
    e = exm[d]
    cost = n * (2 * 0.85 + 0.5 * 0.25 * 2.0)
    if not bracket:
        p = dirn * exr[d]
        w = cminL[d, e - 1] if dirn > 0 else -cmaxH[d, e - 1]
    elif dirn > 0:
        ttp = first_ge(cmaxH[d], tp_pts + 0.25, e)
        tsl = first_le(cminL[d], -sl_pts, e)
        if tsl < e and tsl <= ttp:
            p = min(-sl_pts, Or[d, tsl]) - 1.5 * 0.25
            w = p
        elif ttp < e:
            p = tp_pts
            w = cminL[d, ttp]
        else:
            p = exr[d]
            w = cminL[d, e - 1]
    else:
        ttp = first_le(cminL[d], -tp_pts - 0.25, e)
        tsl = first_ge(cmaxH[d], sl_pts, e)
        if tsl < e and tsl <= ttp:
            p = -(max(sl_pts, Or[d, tsl]) + 1.5 * 0.25)
            w = p
        elif ttp < e:
            p = tp_pts
            w = -cmaxH[d, ttp]
        else:
            p = -exr[d]
            w = -cmaxH[d, e - 1]
    pnl = n * 2.0 * p - cost
    worst = min(n * 2.0 * w - cost, pnl, 0.0)
    return pnl, worst


@njit(cache=True)
def _next(idx, pool_n, block):
    if np.random.random() < 1.0 / block:
        return np.random.randint(0, pool_n)
    return (idx + 1) % pool_n


@njit(cache=True)
def sim_eval(pool, mode, bracket, tp_fixed, sl_cfg, n, sims, seed, Or, cmaxH, cminL, exm, exr):
    """P(pass) and mean days. tp_fixed <= 0 -> take-profit = what is left to the target (+ costs)."""
    np.random.seed(seed)
    passed, tot_days = 0, 0
    P = len(pool)
    for a in range(sims):
        bal, floor, locked = 50000.0, 48000.0, False
        idx = np.random.randint(0, P)
        for day in range(250):
            if day > 0:
                idx = _next(idx, P, 20)
            d = pool[idx]
            dirn = 1.0 if mode == 1 else (1.0 if np.random.random() < 0.5 else -1.0)
            cost = n * (2 * 0.85 + 0.25)
            remaining = 53000.0 - bal
            tp = remaining + cost if tp_fixed <= 0 else min(tp_fixed, remaining + cost)
            sl = min(sl_cfg, bal - floor - 50.0)
            if sl < 2.0:
                sl = 2.0
            pnl, worst = day_pnl(d, dirn, n, bracket, tp / (n * 2.0), sl / (n * 2.0), Or, cmaxH, cminL, exm, exr)
            if worst <= -1200.0:
                pnl, worst = -1200.0, -1200.0
            tot_days += 1
            if bal + worst <= floor:
                break
            bal += pnl
            if bal <= floor:
                break
            if not locked and bal >= 52100.0:
                floor, locked = 50100.0, True
            elif not locked:
                floor = max(floor, bal - 2000.0)
            if bal - 50000.0 >= 3000.0:
                passed += 1
                break
    return passed / sims, tot_days / sims


@njit(cache=True)
def sim_funded(pool, mode, bracket, tpd, sld, n, cap_mode, sims, seed, Or, cmaxH, cminL, exm, exr, caps):
    """Mean money paid to the trader (after the 90% split), share with >= 1 payout, mean days."""
    np.random.seed(seed)
    P = len(pool)
    paid_tot, any_pay, tot_days = 0.0, 0, 0
    for a in range(sims):
        bal, floor, locked = 50000.0, 48000.0, False
        cyc_start, cyc_days, cyc_best, k, got = 50000.0, 0, 0.0, 0, 0.0
        idx = np.random.randint(0, P)
        for day in range(500):
            if k >= len(caps):
                break
            if day > 0:
                idx = _next(idx, P, 20)
            d = pool[idx]
            dirn = 1.0 if mode == 1 else (1.0 if np.random.random() < 0.5 else -1.0)
            sl = min(sld, bal - floor - 50.0)
            if sl < 2.0:
                sl = 2.0
            pnl, worst = day_pnl(d, dirn, n, bracket, tpd / (n * 2.0), sl / (n * 2.0), Or, cmaxH, cminL, exm, exr)
            if worst <= -1200.0:
                pnl, worst = -1200.0, -1200.0
            tot_days += 1
            if bal + worst <= floor:
                break
            bal += pnl
            if bal <= floor:
                break
            if not locked and bal >= 52100.0:
                floor, locked = 50100.0, True
            elif not locked:
                floor = max(floor, bal - 2000.0)
            cyc_days += 1
            cyc_best = max(cyc_best, pnl)
            cp = bal - cyc_start
            room = bal - 52100.0
            need = 500.0 if cap_mode == 0 else caps[k]
            if cyc_days >= 3 and cp >= 500.0 and cyc_best <= 0.40 * cp and room >= need:
                amt = min(caps[k], room)
                bal -= amt
                got += amt * 0.9
                k += 1
                cyc_start, cyc_days, cyc_best = bal, 0, 0.0
        paid_tot += got
        if got > 0:
            any_pay += 1
    return paid_tot / sims, any_pay / sims, tot_days / sims


EVAL = [("G", 0, 0.0, 0.0, 1)] + [(f"B(tp={'rem' if tp <= 0 else int(tp)},sl={int(sl)},n={n})", 1, tp, sl, n)
                                    for tp in (0.0, 1500.0) for sl in (600.0, 1150.0) for n in (10, 40)]
FUNDED = [(f"{name}/{pay}", br, tpd, sld, n, cm) for name, br, tpd, sld, n in
          [("G", 0, 0.0, 0.0, 1)] + [(f"S(tp={int(t)},sl={int(s)})", 1, t, s, 10) for t in (800.0, 1500.0) for s in (500.0, 1000.0)]
          for pay, cm in (("asap", 0), ("cap", 1))]


def evaluate(pool, mode, paths, caps):
    Or, cmaxH, cminL, exm, exr = paths
    ev = {name: sim_eval(pool, mode, br, tp, sl, n, SIMS, 7, Or, cmaxH, cminL, exm, exr) for name, br, tp, sl, n in EVAL}
    fu = {name: sim_funded(pool, mode, br, tpd, sld, n, cm, SIMS, 11, Or, cmaxH, cminL, exm, exr, caps)
          for name, br, tpd, sld, n, cm in FUNDED}
    return ev, fu


def pair_ev(ev, fu, e, f, fee):
    return ev[e][0] * fu[f][0] - fee


def main():
    h = frozen_hash()
    fr = load_rules("lucid_pro_50k_funded")
    caps = np.array(fr["payout_caps"], float)
    fee, fee_d = fr["eval_fee"], fr["eval_fee_discounted"]
    days, *paths = build_paths()
    paths = tuple(paths)
    print(f"{len(days)} sessions {days[0].date()} .. {days[-1].date()}", flush=True)
    res = {"protocol_sha256": h, "code_hash": code_hash(), "script_sha256": sha(text_bytes(Path(__file__)))[:16],
           "sessions": len(days), "modes": {}}
    for mname, mode in (("zero_edge", 0), ("drift", 1)):
        out = {}
        for pname, (lo, hi) in (("selection", SEL), ("validation", VAL)):
            pool = np.flatnonzero((days >= lo) & (days <= hi)).astype(np.int64)
            ev, fu = evaluate(pool, mode, paths, caps)
            out[pname] = {"eval": {k: {"p_pass": v[0], "days": v[1]} for k, v in ev.items()},
                          "funded": {k: {"payout": v[0], "p_any_payout": v[1], "days": v[2]} for k, v in fu.items()},
                          "pairs": {f"{e} x {f}": pair_ev(ev, fu, e, f, fee) for e in ev for f in fu}}
        sel = out["selection"]["pairs"]
        best = max(sel, key=sel.get)
        base = "G x G/asap"
        val = out["validation"]["pairs"]
        out["selected_pair"] = best
        out["selected_ev_selection"] = sel[best]
        out["selected_ev_validation_list"] = val[best]
        out["selected_ev_validation_discounted"] = val[best] + fee - fee_d
        out["baseline_ev_validation_list"] = val[base]
        out["baseline_ev_selection_list"] = sel[base]
        if mode == 0:
            out["decision"] = ("STRUCTURAL EDGE" if val[best] >= 100 and val[best] - val[base] >= 100
                               else "NO STRUCTURAL EDGE (Lucid ~fair to a no-edge trader; winners are variance)")
        else:
            out["decision"] = "BETTER PLAY" if val[best] - val[base] >= 50 else "NO BETTER PLAY than the naive hold"
        res["modes"][mname] = out
        print(f"{mname}: selected {best}  EV sel ${sel[best]:.0f}  val ${val[best]:.0f} (list)  baseline G x G val "
              f"${val[base]:.0f}  -> {out['decision']}", flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "result.json").write_text(json.dumps(res, indent=2, default=str))
    if not any(v.get("protocol_sha256") == h for v in ledger.read(ledger.VERDICTS)):
        ledger.append(ledger.VERDICTS, [{"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "family": FAM,
                                         "stage": "exploration", "protocol_sha256": h,
                                         "verdict": {m: v["decision"] for m, v in res["modes"].items()}}])


if __name__ == "__main__":
    main()

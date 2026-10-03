"""Liquidity & timing mechanisms (liquidity@v1). Runs exactly results/studies/liquidity/protocol.md (refuses if changed).

    python scripts/study_liquidity.py      -> results/studies/liquidity/result.json (+ events.csv)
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
from propfarm.lab import ledger  # noqa: E402
from propfarm.lab.data import load_research  # noqa: E402
from propfarm.lab.provenance import code_hash, sha, text_bytes  # noqa: E402
from propfarm.strategies.rebalance import nyse_open  # noqa: E402

OUT = ROOT / "results" / "studies" / "liquidity"
PROTOCOL = OUT / "protocol.md"
FAM = "liquidity@v1"
TICK = 0.25
COST_PTS = {"NQ": 2.20 / 2.0, "ES": 2.95 / 5.0}            # round trip in points (MNQ $2/pt, MES $5/pt)
MARKETS = {"NQ": "MNQX", "ES": "ESX"}
LEVELS = ["PD", "ON", "ASIA", "LONDON"]
NAMED = [570, 600, 840, 1200, 120]                          # 09:30, 10:00, 14:00, 20:00, 02:00 (ET minutes)
DISC_END = pd.Timestamp("2017-12-31")


def frozen_hash() -> str:
    recs = [r for r in ledger.read(ledger.TRIALS) if r.get("family") == FAM]
    h = sha(text_bytes(PROTOCOL))
    if not recs or h != recs[0]["protocol_sha256"]:
        raise SystemExit("protocol.md missing from the ledger or changed after it was frozen - refusing to run")
    return h


@njit(cache=True)
def bracket(o, h, l, start, end, d, entry, stop, target):
    """Trade from bar `start` (entry at its open) to bar `end` (exit at its open). Stop first if both touch.
    Returns (gross points in direction d, exit kind 0=stop 1=target 2=time, MFE pts, MAE pts)."""
    mfe, mae = 0.0, 0.0
    for k in range(start, end):
        if d > 0:
            mae = max(mae, entry - l[k])
            if l[k] <= stop:
                return min(stop, o[k]) - entry, 0, mfe, mae
            mfe = max(mfe, h[k] - entry)
            if h[k] >= target + 0.25:
                return target - entry, 1, mfe, mae
        else:
            mae = max(mae, h[k] - entry)
            if h[k] >= stop:
                return entry - max(stop, o[k]), 0, mfe, mae
            mfe = max(mfe, entry - l[k])
            if l[k] <= target - 0.25:
                return entry - target, 1, mfe, mae
    return d * (o[end] - entry), 2, mfe, mae


def prepare(sym: str):
    m1, d1 = load_research(sym)
    loc = m1.index.tz_convert("America/New_York").tz_localize(None)
    df = pd.DataFrame({"o": m1["open"].to_numpy(float), "h": m1["high"].to_numpy(float), "l": m1["low"].to_numpy(float),
                       "c": m1["close"].to_numpy(float), "adj": m1["adj"].to_numpy(float),
                       "min": (loc.hour * 60 + loc.minute).to_numpy(),
                       "td": pd.DatetimeIndex(trading_day(m1.index)).normalize()}, index=m1.index)
    days = pd.DatetimeIndex(sorted(set(df["td"])))
    days = days[nyse_open(days)]
    tdv = df["td"].values
    starts = np.searchsorted(tdv, days.values, "left")
    ends = np.searchsorted(tdv, days.values, "right")
    dc = d1["close"] - d1["adj"]
    dc.index = pd.DatetimeIndex(dc.index.tz_localize(None)).normalize()
    ma20 = dc.rolling(20).mean()
    return df, days, starts, ends, dc, ma20


def day_levels(seg: pd.DataFrame, prev_rth: pd.DataFrame) -> dict:
    mn = seg["min"].values
    even = (mn >= 18 * 60)
    pre = even | (mn < 570)
    out = {}
    if len(prev_rth):
        out["PD"] = (prev_rth["h"].max(), prev_rth["l"].min())
    on = seg[pre]
    if len(on):
        out["ON"] = (on["h"].max(), on["l"].min())
    asia = seg[(mn >= 20 * 60) & (mn < 24 * 60)]
    if len(asia):
        out["ASIA"] = (asia["h"].max(), asia["l"].min())
    lon = seg[(mn >= 120) & (mn < 300)]
    if len(lon):
        out["LONDON"] = (lon["h"].max(), lon["l"].min())
    return out


def sweep_events(mk: str, df, days, starts, ends, dc, ma20) -> tuple[pd.DataFrame, dict]:
    rows, first_breach = [], {}
    o_all, h_all, l_all, c_all = (df[k].to_numpy() for k in ("o", "h", "l", "c"))
    adj_all, min_all = df["adj"].to_numpy(), df["min"].to_numpy()
    idx_all = df.index
    prev_rth = None
    cost = COST_PTS[mk]
    for di, D in enumerate(days):
        a, b = starts[di], ends[di]
        seg = df.iloc[a:b]
        mn = min_all[a:b]
        rth = seg[(mn >= 570) & (mn < 960)]
        lv = day_levels(seg, prev_rth) if prev_rth is not None else day_levels(seg, seg.iloc[:0])
        prev_rth = rth if len(rth) else prev_rth
        win = np.flatnonzero((mn >= 570) & (mn < 720)) + a
        noon = np.flatnonzero(mn == 720)
        if len(win) < 10:
            continue
        end_bar = (noon[0] + a) if len(noon) else win[-1]
        real = c_all[win[0]] - adj_all[win[0]]
        prev = dc[dc.index < D]
        trend = 0
        if len(prev) >= 20 and np.isfinite(ma20[prev.index[-1]]):
            trend = 1 if prev.iloc[-1] > ma20[prev.index[-1]] else -1
        for lt, (hi, lo) in lv.items():
            for side, lvl in ((1, hi), (-1, lo)):
                hit = win[(h_all[win] >= lvl + TICK)] if side > 0 else win[(l_all[win] <= lvl - TICK)]
                if not len(hit):
                    continue
                i = hit[0]
                first_breach[(D, lt, side)] = idx_all[i]
                look = [k for k in range(i, min(i + 5, end_bar))]
                back = [k for k in look if (c_all[k] <= lvl if side > 0 else c_all[k] >= lvl)]
                if back:
                    j, kind = back[0], "reclaim"
                    d = -side
                    ext = h_all[i:j + 1].max() if side > 0 else l_all[i:j + 1].min()
                    stop = ext + TICK if side > 0 else ext - TICK
                else:
                    if len(look) < 5:
                        continue
                    j, kind = look[-1], "acceptance"
                    d = side
                    ext = l_all[i:j + 1].min() if side > 0 else h_all[i:j + 1].max()
                    stop = ext - TICK if side > 0 else ext + TICK
                if j + 1 >= end_bar:
                    continue
                entry = o_all[j + 1]
                risk = (entry - stop) * d
                if risk <= 0:
                    continue
                target = entry + d * 2 * risk
                g, ex, mfe, mae = bracket(o_all, h_all, l_all, j + 1, end_bar, float(d), entry, stop, target)
                cpts = cost + (TICK if ex == 0 else 0.0)
                others = [v[0] if side > 0 else v[1] for k, v in lv.items() if k != lt]
                eq = any(abs(lvl - x) <= 0.0005 * real for x in others)
                rows.append({"market": mk, "day": D, "level": lt, "side": side, "kind": kind, "dir": d,
                             "event_time": idx_all[i], "signal_time": idx_all[j], "risk_pts": risk,
                             "gross_R": g / risk, "net_R": (g - cpts) / risk, "exit": int(ex), "mfe_R": mfe / risk,
                             "mae_R": mae / risk, "equal": bool(eq), "early": bool(min_all[i] < 600),
                             "trend_ok": bool(trend == d)})
    return pd.DataFrame(rows), first_breach


def clock_trades(mk: str, df, days, starts, ends) -> pd.DataFrame:
    o_all, h_all, l_all, c_all = (df[k].to_numpy() for k in ("o", "h", "l", "c"))
    min_all = df["min"].to_numpy()
    cost = COST_PTS[mk]
    clocks = [m for m in list(range(18 * 60 + 30, 24 * 60, 30)) + list(range(0, 16 * 60 + 1, 30))]
    rows = []
    for di, D in enumerate(days):
        a, b = starts[di], ends[di]
        mn = min_all[a:b]
        pos = {int(m): a + k for k, m in enumerate(mn)}
        flat = pos.get(16 * 60 + 44)
        last = b - 1 if flat is None else flat
        for C in clocks:
            if C == 570:
                w0, w1, ent = pos.get(570), pos.get(574), pos.get(575)
            else:
                w0, w1, ent = pos.get((C - 30) % 1440), pos.get((C - 1) % 1440), pos.get(C)
            if w0 is None or w1 is None or ent is None or not (w0 <= w1 < ent):
                continue
            ex = pos.get((C + 90) % 1440)
            if ex is None or ex <= ent or ex > last:
                ex = last
            if ex <= ent:
                continue
            move = c_all[w1] - o_all[w0]
            if move == 0:
                continue
            d = -1.0 if move > 0 else 1.0
            entry = o_all[ent]
            stop = h_all[w0:w1 + 1].max() + TICK if d < 0 else l_all[w0:w1 + 1].min() - TICK
            risk = (entry - stop) * d
            if risk <= 0:
                continue
            g, kind, _, _ = bracket(o_all, h_all, l_all, ent, ex, d, entry, stop, entry + d * 2 * risk)
            cpts = cost + (TICK if kind == 0 else 0.0)
            rows.append({"market": mk, "day": D, "clock": C, "named": C in NAMED, "net_R": (g - cpts) / risk,
                         "gross_R": g / risk})
    return pd.DataFrame(rows)


def extremes(df, days, starts, ends) -> dict:
    """B1: share of sessions whose high or low prints within +-5 minutes of each clock."""
    h_all, l_all, min_all = df["h"].to_numpy(), df["l"].to_numpy(), df["min"].to_numpy()
    hits = {}
    clocks = list(range(18 * 60 + 30, 24 * 60, 30)) + list(range(0, 16 * 60 + 1, 30))
    n = 0
    for di in range(len(days)):
        a, b = starts[di], ends[di]
        mn = min_all[a:b]
        if b - a < 300:
            continue
        n += 1
        th, tl = mn[np.argmax(h_all[a:b])], mn[np.argmin(l_all[a:b])]
        for C in clocks:
            dh = min(abs(th - C), 1440 - abs(th - C))
            dl = min(abs(tl - C), 1440 - abs(tl - C))
            hits[C] = hits.get(C, 0) + int(dh <= 5 or dl <= 5)
    named = {f"{C // 60:02d}:{C % 60:02d}": hits.get(C, 0) / n for C in NAMED}
    others = [v / n for C, v in hits.items() if C not in NAMED]
    return {"sessions": n, "named": named, "other_clocks_mean": float(np.mean(others)),
            "other_clocks_max": float(np.max(others))}


def tstat(x) -> float:
    x = np.asarray(x, float)
    return float(np.sqrt(len(x)) * x.mean() / x.std(ddof=1)) if len(x) > 1 and x.std(ddof=1) > 0 else float("nan")


def summarize(ev: pd.DataFrame) -> dict:
    return {"n": int(len(ev)), "net_R": float(ev["net_R"].mean()) if len(ev) else float("nan"),
            "t": tstat(ev["net_R"]), "gross_R": float(ev["gross_R"].mean()) if len(ev) else float("nan"),
            "target_hit": float((ev["exit"] == 1).mean()) if "exit" in ev and len(ev) else float("nan"),
            "median_risk_pts": float(ev["risk_pts"].median()) if "risk_pts" in ev and len(ev) else float("nan")}


def main() -> None:
    h = frozen_hash()
    prep = {mk: prepare(sym) for mk, sym in MARKETS.items()}
    events, breach, clocks, ext = {}, {}, {}, {}
    for mk, (df, days, s, e, dc, ma20) in prep.items():
        events[mk], breach[mk] = sweep_events(mk, df, days, s, e, dc, ma20)
        clocks[mk] = clock_trades(mk, df, days, s, e)
        ext[mk] = extremes(df, days, s, e)
        print(mk, len(events[mk]), "sweep events,", len(clocks[mk]), "clock trades", flush=True)
    for mk in MARKETS:                                   # SMT: the other index did not take its same level by the signal
        other = "ES" if mk == "NQ" else "NQ"
        ev = events[mk]
        ev["smt"] = [not (breach[other].get((d, lt, sd)) is not None and breach[other][(d, lt, sd)] <= t)
                     for d, lt, sd, t in zip(ev["day"], ev["level"], ev["side"], ev["signal_time"])]
    nq, es = events["NQ"], events["ES"]
    disc, conf = nq[nq["day"] <= DISC_END], nq[nq["day"] > DISC_END]
    res = {"protocol_sha256": h, "code_hash": code_hash(), "script_sha256": sha(text_bytes(Path(__file__)))[:16],
           "partA": {"primary": {}, "conditions": {}}, "partB": {}}
    passes = []
    for lt in LEVELS:
        for kind in ("reclaim", "acceptance"):
            cell = f"{lt}/{kind}"
            sel = lambda x: x[(x["level"] == lt) & (x["kind"] == kind)]
            r = {"discovery_NQ": summarize(sel(disc)), "confirm_NQ": summarize(sel(conf)), "ES": summarize(sel(es))}
            res["partA"]["primary"][cell] = r
            if r["discovery_NQ"]["n"] >= 200 and r["discovery_NQ"]["net_R"] > 0 and r["discovery_NQ"]["t"] >= 2.50:
                passes.append(("A", cell, None))
            for cond in ("smt", "equal", "early", "trend_ok"):
                sub = lambda x: sel(x)[sel(x)[cond]]
                res["partA"]["conditions"][f"{cell}|{cond}"] = {"discovery_NQ": summarize(sub(disc)),
                                                                 "confirm_NQ": summarize(sub(conf)),
                                                                 "ES": summarize(sub(es))}
    cands = [(k, v["discovery_NQ"]) for k, v in res["partA"]["conditions"].items()
             if v["discovery_NQ"]["n"] >= 150 and v["discovery_NQ"]["net_R"] > 0 and v["discovery_NQ"]["t"] >= 2.0]
    cands = sorted(cands, key=lambda kv: -kv[1]["t"])[:3]
    passes += [("A", k, None) for k, _ in cands]
    cq = clocks["NQ"]
    cd, cc = cq[cq["day"] <= DISC_END], cq[cq["day"] > DISC_END]
    ce = clocks["ES"]

    def bstat(x):
        nmf, otf = x[x["named"]], x[~x["named"]]
        nm, ot = nmf["net_R"], otf["net_R"]
        diff = nm.mean() - ot.mean()
        se = np.sqrt(nm.var(ddof=1) / len(nm) + ot.var(ddof=1) / len(ot))
        by = {f"{C // 60:02d}:{C % 60:02d}": summarize(x[x["clock"] == C]) for C in NAMED}
        return {"named": summarize(nmf), "control": summarize(otf), "diff_R": float(diff),
                "diff_t": float(diff / se), "by_clock": by}
    res["partB"] = {"B1_extremes": ext, "B2_discovery_NQ": bstat(cd), "B2_confirm_NQ": bstat(cc), "B2_ES": bstat(ce)}
    b = res["partB"]["B2_discovery_NQ"]
    if b["diff_t"] >= 2.0 and b["named"]["net_R"] > 0:
        passes.append(("B", "named_clocks", None))
    confirmed = []
    for part, key, _ in passes:
        if part == "A":
            r = res["partA"]["primary"].get(key) or res["partA"]["conditions"][key]
            ok = r["confirm_NQ"]["net_R"] > 0 and r["confirm_NQ"]["t"] >= 2.0 and r["ES"]["net_R"] > 0
        else:
            ok = (res["partB"]["B2_confirm_NQ"]["named"]["net_R"] > 0 and res["partB"]["B2_confirm_NQ"]["named"]["t"] >= 2.0
                  and res["partB"]["B2_ES"]["named"]["net_R"] > 0)
        if ok:
            confirmed.append(key)
    res["discovery_passes"] = [k for _, k, _ in passes]
    res["verdict"] = f"CONFIRMED: {confirmed}" if confirmed else "NOTHING CONFIRMED"
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "result.json").write_text(json.dumps(res, indent=2, default=str))
    pd.concat([events["NQ"], events["ES"]]).to_csv(OUT / "events.csv", index=False)
    if not any(v.get("protocol_sha256") == h for v in ledger.read(ledger.VERDICTS)):
        ledger.append(ledger.VERDICTS, [{"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "family": FAM,
                                         "stage": "exploration", "protocol_sha256": h, "verdict": res["verdict"],
                                         "discovery_passes": res["discovery_passes"]}])
    print("discovery passes:", res["discovery_passes"])
    print("VERDICT:", res["verdict"])


if __name__ == "__main__":
    main()

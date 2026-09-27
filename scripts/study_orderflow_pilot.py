"""Order-flow pilot (exploration). Runs exactly the frozen protocol in results/studies/orderflow_pilot/protocol.md.
Refuses to run if the protocol's hash differs from the one recorded in the ledger before the study was run.

    python scripts/study_orderflow_pilot.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from propfarm.data import store  # noqa: E402
from propfarm.lab import ledger  # noqa: E402
from propfarm.lab.provenance import code_hash, data_hash, sha, text_bytes  # noqa: E402
from propfarm.lab.study import daily_ic, decile_trades, forward, grid, rolling_sum, t_stat  # noqa: E402

OUT = ROOT / "results" / "studies" / "orderflow_pilot"
PROTOCOL = OUT / "protocol.md"
VAULT = "2025-09-01"
HORIZONS = [1, 5, 15, 30]
T_MIN, COST, STRESS = 3.1, 1.10, 1.65


def frozen_hash() -> str:
    recs = [r for r in ledger.read(ledger.TRIALS) if r.get("family") == "orderflow_pilot@v1"]
    if not recs:
        raise SystemExit("protocol was never registered in the ledger")
    h = sha(text_bytes(PROTOCOL))
    if h != recs[0]["protocol_sha256"]:
        raise SystemExit("protocol.md changed after it was frozen - refusing to run")
    return h


def month_of(days) -> np.ndarray:
    return np.array([f"{d.year}-{d.month:02d}" for d in days])


def year_of(days) -> np.ndarray:
    return np.array([d.year for d in days])


def evaluate(name, feat, opens, study):
    rows = []
    for h in HORIZONS:
        ret, ret_d = forward(opens, h), forward(opens, h, delay=1)
        ic = daily_ic(feat, ret)
        t = t_stat(ic)
        sign = float(np.sign(ic.mean()))
        row = {"feature": name, "study": study, "h": h, "days": int(len(ic)), "ic": float(ic.mean()), "t": t}
        # 1) significance, 2) sign stability
        if study == "A":
            by = pd.Series(ic.to_numpy(), index=month_of(ic.index)).groupby(level=0).mean()
            stable = bool((np.sign(by) == sign).all())
            row["ic_by_month"] = {k: round(float(v), 4) for k, v in by.items()}
        else:
            by = pd.Series(ic.to_numpy(), index=year_of(ic.index)).groupby(level=0).mean()
            yrs = by.loc[2011:2025]
            stable = bool((np.sign(yrs) == sign).mean() >= 0.70 and all(np.sign(by.get(y, 0)) == sign for y in (2023, 2024, 2025)))
            row["ic_by_year"] = {int(k): round(float(v), 4) for k, v in by.items()}
            row["share_years_same_sign"] = float((np.sign(yrs) == sign).mean())
        row["signal"] = bool(abs(t) >= T_MIN and stable)
        row["sign_stable"] = stable
        # tradability (computed for every test for the record; only decisive when row["signal"])
        days = np.asarray(feat.index, dtype=object)
        if study == "A":
            cal = feat.loc[[d for d in days if (d.year, d.month) == (2025, 6)]]
            use = feat.loc[[d for d in days if (d.year, d.month) in ((2025, 7), (2025, 8))]]
            vals = cal.to_numpy(float)[:, 5:]
            lo, hi = np.nanquantile(vals, [0.1, 0.9])
            tr = decile_trades(use, ret, lo, hi, sign)
            trd = decile_trades(use, ret_d, lo, hi, sign)
            sub = pd.Series(tr.to_numpy(), index=month_of(tr.index)).groupby(level=0).mean()
            need = ["2025-07", "2025-08"]
        else:
            yrs_all = year_of(days)
            parts, parts_d = [], []
            for y in range(2011, 2026):
                cal = feat.to_numpy(float)[yrs_all == y - 1][:, 5:]
                if not np.isfinite(cal).any():
                    continue
                lo, hi = np.nanquantile(cal, [0.1, 0.9])
                use = feat.loc[days[yrs_all == y]]
                parts.append(decile_trades(use, ret, lo, hi, sign))
                parts_d.append(decile_trades(use, ret_d, lo, hi, sign))
            tr, trd = pd.concat(parts), pd.concat(parts_d)
            sub = pd.Series(tr.to_numpy(), index=year_of(tr.index)).groupby(level=0).mean()
            need = [2023, 2024, 2025]
        row.update({"trades": int(len(tr)), "move_pts": float(tr.mean()), "move_pts_delay1": float(trd.mean()),
                    "net_by_sub": {str(k): round(float(v - COST), 3) for k, v in sub.items()}})
        row["tradable"] = bool(row["move_pts"] >= STRESS and all(sub.get(k, -1) - COST > 0 for k in need)
                               and row["move_pts_delay1"] >= COST)
        row["verdict"] = ("YES" if row["signal"] and row["tradable"] else
                          "SIGNAL, NOT TRADABLE" if row["signal"] else "no signal")
        rows.append(row)
        print(f"  {name:5s} h={h:2d}  IC={row['ic']:+.4f}  t={t:+6.2f}  stable={stable!s:5s}  "
              f"decile move={row['move_pts']:+.3f} pts (delay {row['move_pts_delay1']:+.3f})  -> {row['verdict']}")
    return rows


def main():
    h = frozen_hash()
    px = store.read("MNQX", "1m")
    px = px[px.index < pd.Timestamp(VAULT, tz="UTC")]
    opens = grid(px["open"], before=VAULT)
    fingerprints = {"MNQX": data_hash(px)}
    rows = []

    print("Study A - aggressor flow (NQ trades, Jun-Aug 2025)")
    fl = store.read("NQ_FLOW", "1m")
    fl = fl[fl.index < pd.Timestamp(VAULT, tz="UTC")]
    fingerprints["NQ_FLOW"] = data_hash(fl)
    vol = fl["buy_vol"] + fl["sell_vol"]
    g_delta, g_vol = grid(fl["delta"], VAULT), grid(vol, VAULT)
    g_big = grid(fl["big_buy_vol"] - fl["big_sell_vol"], VAULT)
    oA = opens.loc[g_delta.index.intersection(opens.index)]
    featsA = {
        "d1": g_delta / g_vol.replace(0, np.nan),
        "d5": rolling_sum(g_delta, 5) / rolling_sum(g_vol, 5).replace(0, np.nan),
        "big5": rolling_sum(g_big, 5) / rolling_sum(g_vol, 5).replace(0, np.nan),
        "cvd": g_delta.cumsum(axis=1, skipna=True) / g_vol.cumsum(axis=1, skipna=True).replace(0, np.nan),
    }
    for k, f in featsA.items():
        rows += evaluate(k, f.loc[oA.index], oA, "A")

    print("Study B - top-of-book imbalance (NQ bbo-1m, 2010-2025)")
    bb = store.read("NQ_BBO", "1m", )
    bb = bb[bb.index < pd.Timestamp(VAULT, tz="UTC")]
    fingerprints["NQ_BBO"] = data_hash(bb)
    tot = (bb["bid_sz"] + bb["ask_sz"]).replace(0, np.nan)
    g_imb = grid((bb["bid_sz"] - bb["ask_sz"]) / tot, VAULT)
    oB = opens.loc[g_imb.index.intersection(opens.index)]
    g_imb = g_imb.loc[oB.index]
    featsB = {"imb": g_imb, "imb5": rolling_sum(g_imb, 5) / 5.0}
    for k, f in featsB.items():
        rows += evaluate(k, f, oB, "B")

    # descriptive: RTH quoted spread / top size by year (cost-model check; no decision attached)
    et = bb.index.tz_convert("America/New_York")
    mins = et.hour * 60 + et.minute
    rth = (mins >= 570) & (mins < 960)
    b = bb[rth]
    ticks = (b["spread"] / 0.25).round()
    desc = pd.DataFrame({"median_spread_ticks": ticks.groupby(b.index.year).median(),
                         "share_1tick": (ticks == 1).groupby(b.index.year).mean(),
                         "mean_spread_ticks": ticks.groupby(b.index.year).mean(),
                         "median_bid_sz": b["bid_sz"].groupby(b.index.year).median(),
                         "median_ask_sz": b["ask_sz"].groupby(b.index.year).median()})
    print(desc.round(3).to_string())

    verdicts = [r["verdict"] for r in rows]
    overall = ("YES" if "YES" in verdicts else "SIGNAL, NOT TRADABLE" if "SIGNAL, NOT TRADABLE" in verdicts
               else "NOTHING SIGNIFICANT")
    result = {"protocol_sha256": h, "code_hash": code_hash(), "data": fingerprints, "overall": overall,
              "tests": rows, "rth_book_by_year": {int(k): {c: float(v) for c, v in r.items()} for k, r in desc.iterrows()}}
    (OUT / "result.json").write_text(json.dumps(result, indent=2, default=str))
    done = any(v.get("protocol_sha256") == h for v in ledger.read(ledger.VERDICTS))
    if not done:  # a re-run reproduces the numbers; the verdict is recorded once
        ledger.append(ledger.VERDICTS, [{"family": "orderflow_pilot@v1", "stage": "exploration", "verdict": overall,
                                           "protocol_sha256": h,
                                           "reasons": [f"{r['feature']} h={r['h']}: IC {r['ic']:+.4f} t {r['t']:+.2f}, "
                                                           f"decile move {r['move_pts']:+.2f} pts vs cost {COST}" for r in rows
                                                           if abs(r['t']) >= T_MIN] or ["no test reached |t| >= 3.1"]}])
    print("OVERALL:", overall)


if __name__ == "__main__":
    main()

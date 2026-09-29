"""Gamma audit (results/studies/gamma_audit/protocol.md, frozen 2026-09-29 before running).

G1: does the Baltussen et al. (2021) mechanism exist in our data?  r_LH (15:30->16:00) on r_ROD (prev NYSE close ->
    15:30), split by the latest PUBLISHED SqueezeMetrics GEX sign; HC1 robust t; pooled interaction model.
G2: does vendor GEX add out-of-sample information about the session's realized variance beyond HAR + log VIX?
    Expanding OLS refit monthly, forecasts 2014-01..2025-08, Clark-West test.

Only pre-vault data (< 2025-09-01). Real prices: stored close - adj (difference back-adjusted series).
Usage: python scripts/gamma_audit.py      (writes results/studies/gamma_audit/{result.json,report.md})
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from propfarm.lab.data import load_ext, load_research  # noqa: E402
from propfarm.lab.provenance import sha, text_bytes  # noqa: E402
from propfarm.strategies.common import Days  # noqa: E402
from propfarm.strategies.rebalance import nyse_open  # noqa: E402

OUT = ROOT / "results" / "studies" / "gamma_audit"
START, END = pd.Timestamp("2011-05-01"), pd.Timestamp("2025-08-31")
OOS_START = pd.Timestamp("2014-01-01")
MARKETS = {"ESX": {"label": "ES", "pv": 5.0, "tick": 0.25},      # costed as MES micros (config/execution.yaml)
           "MNQX": {"label": "NQ", "pv": 2.0, "tick": 0.25}}     # costed as MNQ micros
COMMISSION_SIDE, RTH_SPREAD_TICKS = 0.85, 1.0
GEX_STALE_DAYS = 7


# ---------------------------------------------------------------------------------------------------- statistics
def ols(y: np.ndarray, X: np.ndarray) -> dict:
    """OLS with HC1 (White, small-sample scaled) standard errors. X includes the constant."""
    n, k = X.shape
    XtX_inv = np.linalg.pinv(X.T @ X)
    b = XtX_inv @ X.T @ y
    e = y - X @ b
    meat = (X * e[:, None] ** 2).T @ X
    V = XtX_inv @ meat @ XtX_inv * n / (n - k)
    se = np.sqrt(np.diag(V))
    return {"b": b, "se": se, "t": b / se, "n": n, "r2": 1 - (e @ e) / ((y - y.mean()) @ (y - y.mean()))}


def nw_t(x: np.ndarray, lags: int = 5) -> float:
    """t-stat of mean(x) with Newey-West (Bartlett) standard error."""
    x = x - 0.0
    n = len(x)
    u = x - x.mean()
    s = u @ u / n
    for L in range(1, lags + 1):
        s += 2 * (1 - L / (lags + 1)) * (u[L:] @ u[:-L]) / n
    return float(x.mean() / np.sqrt(s / n))


def plain_t(x: np.ndarray) -> float:
    return float(x.mean() / (x.std(ddof=1) / np.sqrt(len(x))))


# ---------------------------------------------------------------------------------------------------- data
def price_at(days: Days, clock: str) -> tuple[np.ndarray, np.ndarray]:
    """(stored close, adj) of the last 1m bar that ended by `clock` on each day (same rule as Days.close_before)."""
    p = days.pos(clock)
    q = p - 1
    ok = p > 0
    ok[ok] &= (days.idx[p[ok]] - days.idx[q[ok]]) <= pd.Timedelta(minutes=5)
    adj = days.m1["adj"].to_numpy(float)
    qq = np.clip(q, 0, None)
    return np.where(ok, days.c[qq], np.nan), np.where(ok, adj[qq], np.nan)


def session_close(days: Days) -> tuple[np.ndarray, np.ndarray]:
    """Cash close: the 16:00 price, or on an early close the last bar before 16:00 if it is after 12:00 ET."""
    c16, a16 = price_at(days, "16:00")
    p = days.idx.searchsorted(days.ts("16:00"), side="left") - 1
    ok = p >= 0
    t_last = days.idx[np.clip(p, 0, None)]
    same = ok & np.asarray(t_last >= days.ts("12:00"))
    adj = days.m1["adj"].to_numpy(float)
    c_last = np.where(same, days.c[np.clip(p, 0, None)], np.nan)
    a_last = np.where(same, adj[np.clip(p, 0, None)], np.nan)
    fin = np.isfinite(c16)
    return np.where(fin, c16, c_last), np.where(fin, a16, a_last)


def known_before(s: pd.Series, dates: pd.DatetimeIndex, stale_days: int | None = None) -> np.ndarray:
    """Value of the last row dated strictly before each date (published before that session's open)."""
    s = s.dropna().sort_index()
    idx = s.index.tz_localize(None) if s.index.tz is not None else s.index
    idx = pd.DatetimeIndex(idx).normalize()
    pos = idx.searchsorted(dates, side="left") - 1
    ok = pos >= 0
    vals = np.where(ok, s.to_numpy(float)[np.clip(pos, 0, None)], np.nan)
    if stale_days is not None:
        age = (dates - idx[np.clip(pos, 0, None)]).days.to_numpy()
        vals = np.where(ok & (age <= stale_days), vals, np.nan)
    return vals


def low_rank(s: pd.Series, n: int = 252, minp: int = 126) -> pd.Series:
    """Rank (0..1) of each value among the previous n finite values (same definition as gamma.py)."""
    def f(w):
        last, prev = w[-1], w[:-1]
        prev = prev[np.isfinite(prev)]
        return (prev < last).mean() if np.isfinite(last) and len(prev) >= minp else np.nan
    return s.rolling(n + 1, min_periods=1).apply(f, raw=True)


def build(sym: str, gex: pd.Series, gex_rank: pd.Series, vix: pd.Series) -> pd.DataFrame:
    m1, d1 = load_research(sym)
    days = Days(m1, d1)
    dates = pd.DatetimeIndex(days.days).normalize()
    nyse = nyse_open(dates)
    c1530, a1530 = price_at(days, "15:30")
    c1600, _ = price_at(days, "16:00")
    cc, ca = session_close(days)

    # previous NYSE session's cash close (skip non-NYSE days in the chain)
    prev_c = np.full(len(dates), np.nan)
    prev_a = np.full(len(dates), np.nan)
    last_c = last_a = np.nan
    for i in range(len(dates)):
        if not nyse[i]:
            continue
        prev_c[i], prev_a[i] = last_c, last_a
        if np.isfinite(cc[i]):
            last_c, last_a = cc[i], ca[i]
        else:
            last_c = last_a = np.nan                     # missing close: do not bridge over it

    r_rod = (c1530 - prev_c) / (prev_c - prev_a)
    r_lh = (c1600 - c1530) / (c1530 - a1530)
    pts_lh = c1600 - c1530

    # realized variance, 5-minute log returns 09:30..16:00 on real prices
    clocks = [f"{h:02d}:{m:02d}" for h in range(9, 17) for m in range(0, 60, 5)
              if (h, m) >= (9, 30) and (h, m) <= (16, 0)]
    P = np.column_stack([price_at(days, c)[0] for c in clocks])
    A = np.column_stack([price_at(days, c)[1] for c in clocks])
    r = np.log1p(np.diff(P, axis=1) / (P[:, :-1] - A[:, :-1]))
    nfin = np.isfinite(r).sum(axis=1)
    rv = np.nansum(r ** 2, axis=1) * (r.shape[1] / np.maximum(nfin, 1))
    rv = np.where(nfin >= 70, rv, np.nan)

    df = pd.DataFrame({"nyse": nyse, "full": np.isfinite(c1600) & np.isfinite(c1530), "r_rod": r_rod, "r_lh": r_lh,
                       "pts_lh": pts_lh, "log_rv": np.log(np.where(rv > 0, rv, np.nan))}, index=dates)
    df["gex"] = known_before(gex, dates, GEX_STALE_DAYS)
    df["gex_rank"] = known_before(gex_rank, dates, GEX_STALE_DAYS)
    df["log_vix"] = np.log(known_before(vix, dates, GEX_STALE_DAYS))
    df = df[(df.index >= START) & (df.index <= END) & df.nyse & df.full]
    # HAR lags over the full-session series (known before the session opens)
    lr = df["log_rv"]
    df["har1"] = lr.shift(1)
    df["har5"] = lr.shift(1).rolling(5, min_periods=5).mean()
    df["har22"] = lr.shift(1).rolling(22, min_periods=22).mean()
    df["neg"] = (df["gex"] < 0).astype(float).where(df["gex"].notna())
    return df


# ---------------------------------------------------------------------------------------------------- tests
def g1(df: pd.DataFrame, pv: float, tick: float) -> dict:
    d = df.dropna(subset=["r_rod", "r_lh", "neg"])
    d = d[np.isfinite(d.r_rod) & np.isfinite(d.r_lh)]
    out = {"n_sessions": int(len(d)), "n_neg": int(d.neg.sum())}
    for name, sub in (("neg", d[d.neg == 1]), ("non_neg", d[d.neg == 0]), ("all", d)):
        X = np.column_stack([np.ones(len(sub)), sub.r_rod.to_numpy()])
        f = ols(sub.r_lh.to_numpy(), X)
        out[name] = {"n": f["n"], "slope": float(f["b"][1]), "t": float(f["t"][1]), "r2": float(f["r2"])}
    X = np.column_stack([np.ones(len(d)), d.r_rod, d.neg, d.r_rod * d.neg])
    f = ols(d.r_lh.to_numpy(), X)
    out["pooled"] = {k: {"coef": float(f["b"][i]), "t": float(f["t"][i])}
                     for i, k in enumerate(["a", "b_r_rod", "c_neg", "d_r_rod_x_neg"])}
    neg = d[d.neg == 1]
    g = np.sign(neg.r_rod) * neg.pts_lh
    cost_pts = 2 * COMMISSION_SIDE / pv + RTH_SPREAD_TICKS * tick      # round trip: 2 commissions + 2 half-spreads
    out["econ_neg"] = {"mean_gross_pts": float(g.mean()), "t_gross": plain_t(g.to_numpy()),
                       "round_trip_cost_pts": cost_pts, "mean_net_pts": float(g.mean() - cost_pts),
                       "mean_net_usd_per_micro": float((g.mean() - cost_pts) * pv)}
    ga = np.sign(d.r_rod) * d.pts_lh
    out["econ_all"] = {"mean_gross_pts": float(ga.mean()), "t_gross": plain_t(ga.to_numpy())}
    # by-period stability (descriptive only)
    per = {}
    for lo, hi in (("2011", "2015"), ("2016", "2020"), ("2021", "2025")):
        s = d[(d.index >= f"{lo}-01-01") & (d.index <= f"{hi}-12-31") & (d.neg == 1)]
        if len(s) >= 30:
            ff = ols(s.r_lh.to_numpy(), np.column_stack([np.ones(len(s)), s.r_rod]))
            per[f"{lo}-{hi}"] = {"n_neg": int(len(s)), "slope": float(ff["b"][1]), "t": float(ff["t"][1])}
        else:
            per[f"{lo}-{hi}"] = {"n_neg": int(len(s))}
    out["neg_by_period"] = per
    return out


def g2(df: pd.DataFrame) -> dict:
    base_cols = ["har1", "har5", "har22", "log_vix"]
    full_cols = base_cols + ["neg", "gex_rank"]
    d = df.dropna(subset=["log_rv"] + full_cols)
    months = pd.period_range(OOS_START, END, freq="M")
    rows = []
    for M in months:
        m0 = M.start_time
        tr = d[d.index < m0]
        te = d[(d.index >= m0) & (d.index <= M.end_time)]
        if not len(te):
            continue
        fc = {}
        for name, cols in (("base", base_cols), ("full", full_cols)):
            X = np.column_stack([np.ones(len(tr)), tr[cols].to_numpy()])
            b = np.linalg.lstsq(X, tr.log_rv.to_numpy(), rcond=None)[0]
            fc[name] = np.column_stack([np.ones(len(te)), te[cols].to_numpy()]) @ b
        rows.append(pd.DataFrame({"y": te.log_rv, "f_base": fc["base"], "f_full": fc["full"]}, index=te.index))
    fo = pd.concat(rows)
    e1, e2 = fo.y - fo.f_base, fo.y - fo.f_full
    cw = (e1 ** 2 - (e2 ** 2 - (fo.f_base - fo.f_full) ** 2)).to_numpy()
    X = np.column_stack([np.ones(len(d)), d[full_cols].to_numpy()])
    fin = ols(d.log_rv.to_numpy(), X)
    yrs = {}
    for y, g in fo.groupby(fo.index.year):
        a, b = ((g.y - g.f_base) ** 2).sum(), ((g.y - g.f_full) ** 2).sum()
        yrs[int(y)] = float(1 - b / a)
    return {"n_train_first": int((d.index < OOS_START).sum()), "n_oos": int(len(fo)),
            "oos_mse_base": float((e1 ** 2).mean()), "oos_mse_full": float((e2 ** 2).mean()),
            "oos_r2_gain_vs_base": float(1 - (e2 ** 2).sum() / (e1 ** 2).sum()),
            "oos_r2_base_vs_mean": float(1 - (e1 ** 2).sum() / ((fo.y - fo.y.mean()) ** 2).sum()),
            "clark_west_t_nw5": nw_t(cw, 5), "clark_west_t_plain": plain_t(cw),
            "full_sample_coefs": {k: {"coef": float(fin["b"][i]), "t_hc1": float(fin["t"][i])}
                                  for i, k in enumerate(["const"] + full_cols)},
            "r2_gain_by_year": yrs}


def main() -> None:
    ext = load_ext(["GEX", "VIX"])
    gx = ext["GEX"]["close"].copy()
    gx.index = pd.DatetimeIndex(gx.index.tz_localize(None)).normalize()
    gx = gx.sort_index()
    rank = low_rank(gx)
    vix = ext["VIX"]["close"].copy()
    vix.index = pd.DatetimeIndex(vix.index.tz_localize(None)).normalize()

    res = {"protocol_sha256": sha(text_bytes(OUT / "protocol.md")),
           "script_sha256": sha(text_bytes(Path(__file__)))[:16], "markets": {}}
    for sym, spec in MARKETS.items():
        df = build(sym, gx, rank, vix)
        res["markets"][spec["label"]] = {"sessions": int(len(df)), "first": str(df.index[0].date()),
                                         "last": str(df.index[-1].date()),
                                         "neg_share": float(df.neg.mean()),
                                         "G1": g1(df, spec["pv"], spec["tick"]), "G2": g2(df)}

    m = res["markets"]
    g1_hold = {k: (v["G1"]["neg"]["slope"] > 0 and v["G1"]["neg"]["t"] >= 1.65) for k, v in m.items()}
    g2_hold = {k: v["G2"]["clark_west_t_nw5"] >= 1.645 for k, v in m.items()}
    res["decision"] = {"G1_holds": g1_hold, "G1_falsified": not any(g1_hold.values()),
                       "G2_holds": g2_hold, "G2_falsified": not any(g2_hold.values())}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "result.json").write_text(json.dumps(res, indent=2))
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()

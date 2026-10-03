"""Build a self-contained handoff ZIP of propfarm's data + research for an independent reviewer (e.g. ChatGPT).

Uses ONLY files already on disk: no network, no Databento, no credits. Nothing in the repo is modified except the
output folder `handoff/` (git-ignored).

    python scripts/make_handoff.py           -> handoff/propfarm_handoff_<date>.zip          (data + research + code)
    python scripts/make_handoff.py --bbo     -> also handoff/propfarm_handoff_<date>_bbo.zip  (NQ top-of-book + flow)
    python scripts/make_handoff.py --no-data -> research + code only (small)

Market data is cut BEFORE 2025-09-01: Sep 2025 onward is this project's untouched holdout ("vault"). Any idea found
on the handoff data can then be tested once, cleanly, on data the finder never saw.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import zipfile
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
VAULT = pd.Timestamp("2025-09-01", tz="UTC")
FUTURES = {"NQ": "MNQX", "ES": "ESX", "RTY": "RTYX"}
TIMEFRAMES = ["1m", "5m", "15m", "1h", "1d"]
DAILY = ["VIX", "VIX3M", "DXY", "TNX", "TLT", "IEF", "HYG", "SPY", "GEX"]
CODE = ["propfarm", "scripts", "tests", "config", "docs", "main.py", "requirements.txt", "CLAUDE.md", "README.md"]
RESULTS = ["ledger", "prereg", "runs", "studies", "vault", "vault_log.json", "forward"]
SKIP = {"__pycache__", ".pytest_cache", ".git", "handoff", "billing", ".env"}


def _parquet(sym: str, tf: str) -> Path:
    return ROOT / "data" / "parquet" / f"symbol={sym}" / f"timeframe={tf}" / "data.parquet"


def _copy(src: Path, dst: Path) -> None:
    if src.is_dir():
        for p in src.rglob("*"):
            if p.is_file() and not (set(p.relative_to(src).parts) & SKIP) and p.suffix not in (".pyc", ".lock", ".key"):
                q = dst / p.relative_to(src)
                q.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, q)
    elif src.exists():
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)


def _cut(df: pd.DataFrame) -> pd.DataFrame:
    """Keep only rows of CME trading days before the vault (intraday bars from 18:00 ET belong to the NEXT day)."""
    idx = df.index if df.index.tz is not None else df.index.tz_localize("UTC")
    local = idx.tz_convert("America/New_York").tz_localize(None)
    intraday = (idx.hour != 0).any() or (idx.minute != 0).any()
    day = (local + pd.Timedelta(hours=6)).floor("D") if intraday else idx.tz_localize(None).normalize()
    return df[np.asarray(day < VAULT.tz_localize(None))]


def export_data(stage: Path, bbo: bool) -> list[dict]:
    inv = []
    for name, sym in FUTURES.items():
        meta = ROOT / "data" / "parquet" / f"symbol={sym}" / "meta.json"
        if meta.exists():
            _copy(meta, stage / "data" / "futures" / f"{name}_meta.json")
        for tf in TIMEFRAMES:
            p = _parquet(sym, tf)
            if not p.exists():
                continue
            df = _cut(pd.read_parquet(p))
            out = stage / "data" / "futures" / f"{name}_{tf}.parquet"
            out.parent.mkdir(parents=True, exist_ok=True)
            df.to_parquet(out, compression="zstd")
            inv.append({"file": f"data/futures/{name}_{tf}.parquet", "instrument": name, "source_series": sym,
                        "exchange": "CME Globex (Databento GLBX.MDP3)", "resolution": tf, "rows": len(df),
                        "first_utc": str(df.index[0]), "last_utc": str(df.index[-1]),
                        "mb": round(out.stat().st_size / 1e6, 1), "columns": ",".join(df.columns)})
    for name in DAILY:
        p = _parquet(name, "1d")
        if not p.exists():
            continue
        df = _cut(pd.read_parquet(p))
        out = stage / "data" / "daily" / f"{name}.parquet"
        out.parent.mkdir(parents=True, exist_ok=True)
        df.to_parquet(out, compression="zstd")
        inv.append({"file": f"data/daily/{name}.parquet", "instrument": name,
                    "source_series": "SqueezeMetrics (free)" if name == "GEX" else "Yahoo Finance (free)",
                    "exchange": "-", "resolution": "1d", "rows": len(df), "first_utc": str(df.index[0]),
                    "last_utc": str(df.index[-1]), "mb": round(out.stat().st_size / 1e6, 2),
                    "columns": ",".join(df.columns)})
    if bbo:
        for name in ("NQ_BBO", "NQ_FLOW"):
            p = _parquet(name, "1m")
            if p.exists():
                df = _cut(pd.read_parquet(p))
                out = stage.parent / (stage.name + "_bbo") / "data" / "orderbook" / f"{name}_1m.parquet"
                out.parent.mkdir(parents=True, exist_ok=True)
                df.to_parquet(out, compression="zstd")
                inv.append({"file": f"(bbo zip) data/orderbook/{name}_1m.parquet", "instrument": name,
                            "source_series": name, "exchange": "CME Globex (Databento)", "resolution": "1m",
                            "rows": len(df), "first_utc": str(df.index[0]), "last_utc": str(df.index[-1]),
                            "mb": round(out.stat().st_size / 1e6, 1), "columns": ",".join(df.columns)})
    return inv


def _maxdd(net: pd.Series) -> float:
    eq = net.cumsum()
    return float((eq.cummax().clip(lower=0) - eq).max()) if len(eq) else 0.0


def catalog(stage: Path) -> pd.DataFrame:
    rows = []
    for run in sorted((ROOT / "results" / "runs").iterdir()):
        vf = run / "verdict.json"
        if not vf.exists():
            continue
        v = json.loads(vf.read_text())
        fam = v["provenance"]["family"]
        pre = ROOT / "results" / "prereg" / f"{fam}.json"
        p = json.loads(pre.read_text()) if pre.exists() else {}
        oos = v.get("oos", {})
        tests = [f.get("test", "") for f in v.get("folds", []) if f.get("test")]
        tr = run / "oos_trades.csv"
        t = pd.read_csv(tr) if tr.exists() and tr.stat().st_size > 0 else pd.DataFrame()
        sides = t["direction"].value_counts().to_dict() if len(t) else {}
        rows.append({
            "run_id": run.name, "family": fam, "market_series": v["provenance"].get("symbol"),
            "verdict": v.get("verdict"), "fail_reasons": " | ".join(v.get("fail_reasons", [])),
            "hypothesis_and_rules": p.get("hypothesis", ""), "parameter_grid": json.dumps(p.get("grid", "")),
            "ablations": json.dumps(p.get("ablations", "")),
            "research_range": " .. ".join(v["provenance"].get("research_range", [])),
            "walk_forward_test_range": f"{tests[0].split('..')[0]} .. {tests[-1].split('..')[-1]}" if tests else "",
            "folds": v.get("n_folds"), "folds_traded": v.get("n_folds_traded"),
            "oos_trades": oos.get("trades"), "oos_net_usd": oos.get("net"), "oos_gross_usd": oos.get("gross"),
            "oos_costs_usd": oos.get("costs"), "expectancy_usd_per_trade": oos.get("expectancy"),
            "t_stat": oos.get("t_stat"), "profit_factor": oos.get("profit_factor"), "win_rate": oos.get("win_rate"),
            "max_drawdown_usd": _maxdd(t["net_pnl"]) if len(t) else None,
            "long_trades": sides.get(1, 0), "short_trades": sides.get(-1, 0),
            "cost_stress_x1.5_expectancy": v.get("cost_stress", {}).get("expectancy"),
            "nulls_percentile": json.dumps(v.get("nulls", {})), "deflated_sharpe": v.get("dsr"),
            "pbo": v.get("pbo_full_grid"), "robustness_frac": v.get("robustness_frac"),
            "sizing": "1 micro (MNQ / MES / M2K costs)", "costs": json.dumps(v["provenance"].get("execution", {})),
            "trades_file": f"research/results/runs/{run.name}/oos_trades.csv"})
    df = pd.DataFrame(rows)
    out = stage / "research" / "strategy_catalog.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    return df


STUDIES = [  # non-walk-forward studies: (folder, what, verdict) - details in each folder's protocol/report/result
    ("screen500", "500 random intraday rules (ORB, momentum, gap, VWAP, prior-day levels, time of day x follow/fade x "
     "filters/stops/targets/exits); round 1 NQ+ES 2010-17, round 2 2018-25 NQ+ES+RTY", "NOTHING CONFIRMED (0/500 past round 1; median gross ~$0/trade)"),
    ("screen1500", "1,500 rules = 93 non-chart conditions (calendar, own-market state, VIX/rates/dollar/credit, "
     "sessions) x long/short x 8 windows", "NOTHING CONFIRMED (best: rule 1213, t 2.26 vs bar 2.33 -> forward paper test)"),
    ("rotation", "trade the recently best 5 rules of the screen libraries (weekly, 5/20/60-day look-back)", "NO EDGE (0/16 positive)"),
    ("day_hold", "long / trend-filtered long / momentum L/S, 18:00 -> 16:44 every Lucid day", "NO CANDIDATE (drift bet only)"),
    ("overnight_hold", "overnight vs day vs whole-day long on NQ/ES/RTY", "NO CANDIDATE"),
    ("orderflow_pilot", "1-minute aggressor imbalance / big lots / top-of-book imbalance (NQ trades Jun-Aug 2025, BBO 2010-25)", "SIGNAL, NOT TRADABLE (0.2-0.6 pts vs 1.1 pts cost)"),
    ("gamma_audit", "dealer gamma (SqueezeMetrics GEX): late-day momentum mechanism + volatility information", "weak mechanism; volatility info real"),
    ("gamma_risk", "is GEX's info replicable from free variables? does a risk filter help the Lucid drift bet?", "GEX redundant; filter REJECTED"),
    ("basis", "futures-vs-cash basis as leverage demand (Hazelkorn-Moskowitz-Vasudevan 2023)", "REJECTED"),
    ("claude_blind", "Claude as a blind discretionary chart reader on 400 anonymized snapshots", "NO EVIDENCE of skill"),
    ("lucid_economics", "Monte Carlo money model of the LucidPro 50K funnel (eval -> funded -> payouts)", "reference model"),
    ("capacity", "size ladder / slippage model from NQ top-of-book", "reference model"),
    ("month_end_rebalance", "60/40 rebalancing flow (study folder of the lab family)", "FAIL"),
    ("macro_announcement", "announcement premium CPI/NFP/FOMC (study folder of the lab family)", "FAIL"),
    ("gamma_momentum", "gamma-conditioned late-day momentum (study folder of the lab family)", "FAIL/INCONCLUSIVE"),
    ("vault_1213", "one-look holdout test of screen1500 rule 1213 on MNQ 2025-09..2026-08", "3 trades - uninformative"),
    ("vault_trendlong", "one-look holdout test of the trend-long drift bet on MNQ 2025-09..2026-08", "consistent with drift, t 0.67"),
]


def readme(stage: Path, inv: list[dict], cat: pd.DataFrame, bbo: bool) -> None:
    inv_df = pd.DataFrame(inv)
    fut = inv_df[inv_df["file"].str.startswith("data/futures")] if len(inv_df) else inv_df
    lines = [
        f"# propfarm handoff ({date.today()}) - data + research for independent review",
        "",
        "Built by scripts/make_handoff.py from files already on disk (no downloads). Owner: Iso. Goal of the project:",
        "find a REAL, cost-adjusted, out-of-sample edge that survives the LucidPro 50K funded-account rules and pays out.",
        "",
        "## Read first",
        "- Market data stops on 2025-08-31. **2025-09-01 onward is withheld on purpose** (the project's one-look holdout,",
        "  'vault'). Anything you find here can then be tested once on data you never saw. Please do not ask for it",
        "  until a candidate is frozen (rules written down before looking).",
        "- ~2,000+ strategy variants have already been tested here; see research/strategy_catalog.csv,",
        "  research/STUDIES.md and research/results/ledger/*.jsonl (append-only record of every trial). With that many",
        "  trials, a backtest needs a strict multiple-testing bar (Deflated Sharpe / Bonferroni / walk-forward).",
        "",
        "## Data conventions (important)",
        "- Timestamps: UTC, bar OPEN time (a 1m bar stamped 14:30 UTC covers 14:30:00-14:30:59). US cash open = 09:30",
        "  America/New_York. CME trading day D runs from 18:00 ET on the evening before D to 17:00 ET on D.",
        "  Daily files (`*_1d`, data/daily/) are labelled with the date at 00:00 UTC: for futures that is the CME trading",
        "  day (the bar covers 18:00 ET the evening before -> 17:00 ET); for Yahoo/GEX it is the date of that close.",
        "- Futures files are CONTINUOUS front-month series, volume-rolled and DIFFERENCE back-adjusted (Panama):",
        "  `close` etc. include a constant `adj` per contract period. **Real traded price = price - adj.** Point",
        "  differences are exact; percent returns must use real prices (price - adj), not the adjusted levels.",
        "  `contract` = the contract held, `roll` = True on the first bar after a roll.",
        "- NQ = NQ (E-mini Nasdaq-100) 2010-06 .. 2019-05 spliced onto MNQ (Micro) 2019-05 onward at the same expiry",
        "  (identical prices; MNQ volume is smaller). ES = E-mini S&P 500. RTY = E-mini Russell 2000 (CME from 2017-07).",
        "- Volume included (contracts of the series' own contract). No open interest. No trades/quotes in the main zip.",
        "- Costs used in all tests (config/execution.yaml): micros $0.85/side commission + half the spread per side",
        "  (MNQ/MES 1 tick RTH, 2 ticks overnight; M2K 2/3 ticks) + 1 extra tick on stop orders. NQ's real RTH spread",
        "  has been ~2 ticks since 2020, so these costs are slightly optimistic for NQ.",
        "- Daily cross-asset files: Yahoo closes (VIX, VIX3M, DXY, TNX, TLT, IEF, HYG, SPY adjusted) and SqueezeMetrics",
        "  GEX/DIX (the GEX value dated D is published ~05:30 ET on D+1 - use it only from then).",
        "",
        "## Lucid constraints any strategy must survive (docs/lucid_rules.md, verified 2026-09-29)",
        "LucidPro 50K: profit target $3,000; max loss $2,000 trailing on END-OF-DAY balance, locks at $50,100 once the",
        "balance reaches $52,100; daily loss limit $1,200 (soft); max 4 minis / 40 micros; flat by 4:45 PM ET (no",
        "overnight holds); fee ~$192 list (~$115 with discount). Funded payouts: >= $500 profit per cycle, >= 3 days,",
        "largest day <= 40% of the cycle, balance above $52,100, 90% split, caps $2,000 then $2,500. The money model is",
        "propfarm/farm/economics.py (break-even reference: a strategy needs roughly annual Sharpe >= 0.5 after costs).",
        "",
        "## Inventory - futures",
        "| file | rows | first (UTC) | last (UTC) | MB |",
        "|---|---|---|---|---|",
    ]
    lines += [f"| {r.file} | {r.rows:,} | {r.first_utc[:16]} | {r.last_utc[:16]} | {r.mb} |" for r in fut.itertuples()]
    dly = inv_df[~inv_df["file"].str.startswith("data/futures")] if len(inv_df) else inv_df
    if len(dly):
        lines += ["", "## Inventory - daily cross-asset / order book", "| file | rows | first | last | MB |", "|---|---|---|---|---|"]
        lines += [f"| {r.file} | {r.rows:,} | {r.first_utc[:10]} | {r.last_utc[:10]} | {r.mb} |" for r in dly.itertuples()]
    lines += [
        "",
        "Not present at all: CL, GC, ZN/Treasury futures, YM, options chains, open interest, COT. (Quotes exist in the",
        "project for ZN/GC/CL 1m from Databento but were not bought.) Raw per-contract files (all expiries) and NQ",
        f"top-of-book are on the owner's PC; top-of-book is {'in the _bbo zip' if bbo else 'available on request (--bbo)'}.",
        "",
        "## Research artifacts",
        f"- research/strategy_catalog.csv - {len(cat)} walk-forward evaluations (lab families): hypothesis + rules,",
        "  parameter grid, test window, trades, net, expectancy, t, profit factor, max drawdown, nulls, DSR, PBO, verdict",
        "  and reasons. Trade-by-trade logs: research/results/runs/<run>/oos_trades.csv (stitched out-of-sample trades).",
        "- research/STUDIES.md - the non-walk-forward studies (screens of 2,000 rules, rotation, drift, order flow, gamma,",
        "  basis, blind-Claude test, Lucid money model). Each folder has protocol.md (frozen before running), result.json",
        "  and report.md where finished.",
        "- research/results/ledger/ - trials.jsonl (every variant ever run), verdicts.jsonl, corrections.jsonl.",
        "- research/results/forward/ - live paper tests (rule 1213; Claude's daily calls) and their protocols.",
        "- research/docs/research_memory.md - every hypothesis with status; data_gap_map.md - what data can/cannot test.",
        "",
        "## Codebase map (code/)",
        "| piece | where |",
        "|---|---|",
        "| data loader (vault-enforced) | propfarm/lab/data.py (load_research), propfarm/data/store.py |",
        "| contract roll / continuous builder | propfarm/data/continuous.py, propfarm/data/validate.py |",
        "| sessions / CME trading day | propfarm/data/sessions.py |",
        "| backtester (1m, conservative fills, Lucid flat) | propfarm/engine/fast.py (numba), propfarm/engine/backtest.py |",
        "| execution / cost model | propfarm/lab/execution.py, config/execution.yaml, config/instruments.yaml |",
        "| strategy interface | propfarm/lab/registry.py (Family, Context), propfarm/strategies/*.py (signals -> frame) |",
        "| walk-forward + nulls + DSR/PBO + verdict | propfarm/lab/pipeline.py, propfarm/engine/metrics.py, config/research.yaml, config/kill_criteria.yaml |",
        "| lookahead audit | propfarm/lab/audit.py |",
        "| Monte Carlo / Lucid money model | propfarm/farm/economics.py, propfarm/farm/simulator.py, config/firms.yaml |",
        "| capacity / slippage by size | propfarm/farm/capacity.py |",
        "| tests (synthetic data) | tests/ (pytest -q; 159 pass) |",
        "",
        "## Biggest lessons so far (so you don't repeat them)",
        "- Simple intraday price rules on NQ/ES/RTY earn ~0 BEFORE costs; costs (~$2-3 per micro round trip) are the loss.",
        "- Near-misses all share one signature: long-side only, 2021-2024 regime, high PBO -> the post-2021 upward drift.",
        "- The only positive-expectancy Lucid use found is a drift bet (long NQ through the Lucid day) - a bet, not an edge.",
        "- Percent features on back-adjusted prices are distorted unless you use price - adj.",
    ]
    (stage / "README.md").write_text("\n".join(lines) + "\n")
    st = ["# Non-walk-forward studies", "", "| folder | what | verdict |", "|---|---|---|"]
    st += [f"| research/results/studies/{f} | {w} | {v} |" for f, w, v in STUDIES]
    (stage / "research" / "STUDIES.md").write_text("\n".join(st) + "\n")
    pd.DataFrame(inv).to_csv(stage / "data_inventory.csv", index=False)


def zipdir(src: Path, out: Path) -> None:
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p in sorted(src.rglob("*")):
            if p.is_file():
                z.write(p, p.relative_to(src), compress_type=zipfile.ZIP_STORED if p.suffix == ".parquet" else zipfile.ZIP_DEFLATED)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bbo", action="store_true")
    ap.add_argument("--no-data", action="store_true")
    ap.add_argument("--lite", action="store_true", help="skip the 1-minute futures files (5m and slower only)")
    a = ap.parse_args()
    outdir = ROOT / "handoff"
    stage = outdir / f"propfarm_handoff_{date.today():%Y%m%d}"
    for d in (stage, stage.parent / (stage.name + "_bbo")):
        if d.exists():
            shutil.rmtree(d)
    stage.mkdir(parents=True)
    if a.lite:
        TIMEFRAMES.remove("1m")
    inv = [] if a.no_data else export_data(stage, a.bbo)
    for name in RESULTS:
        _copy(ROOT / "results" / name, stage / "research" / "results" / name)
    for p in (ROOT / "results").glob("*.*"):
        _copy(p, stage / "research" / "results" / p.name)
    _copy(ROOT / "docs", stage / "research" / "docs")
    for name in CODE:
        _copy(ROOT / name, stage / "code" / name)
    cat = catalog(stage)
    readme(stage, inv, cat, a.bbo)
    suffix = "_research" if a.no_data else ("_lite" if a.lite else "")
    zips = [(stage, outdir / f"{stage.name}{suffix}.zip")]
    if a.bbo:
        b = stage.parent / (stage.name + "_bbo")
        _copy(stage / "README.md", b / "README.md")
        zips.append((b, outdir / f"{b.name}.zip"))
    for src, out in zips:
        zipdir(src, out)
        print(f"{out}  {out.stat().st_size / 1e6:.1f} MB")
    for src, _ in zips:
        shutil.rmtree(src)


if __name__ == "__main__":
    sys.exit(main())

"""Forward PAPER test of screen1500 rule 1213 (protocol: results/forward/paper_1213_protocol.md). Free, no orders.

    python scripts/forward_1213.py            # decide upcoming sessions, fill finished paper trades, print scorecard

Rule 1213: LONG 1 micro (MNQ / MES / M2K) from 18:00 ET the evening before session S to 09:25 ET on S, when BOTH
  (a) the market's cash index (NDX / S&P 500 / Russell 2000) closed above its 50-day average on the last day before S;
  (b) VIX's last close before S ranks in the top 20% of its previous year (252 closes, >= 126 needed).
Run it every weekday evening after ~17:40 ET (Windows Task Scheduler). It only APPENDS to the decision / outcome CSVs
(every decision carries the time it was made) and latches its verdict once the frozen decision rule triggers.
Do not open-and-save the CSVs in Excel (it can rewrite dates).
"""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from propfarm.data.sessions import ET  # noqa: E402
from propfarm.engine.backtest import ExecConfig  # noqa: E402
from propfarm.engine.fast import Market, simulate_fast  # noqa: E402
from propfarm.lab.execution import ExecutionModel  # noqa: E402
from propfarm.strategies.common import frame  # noqa: E402
from propfarm.strategies.rebalance import nyse_open  # noqa: E402
from propfarm.strategies.wide import _prank  # noqa: E402

OUT = ROOT / "results" / "forward"
DECISIONS, OUTCOMES = OUT / "paper_1213_decisions.csv", OUT / "paper_1213_outcomes.csv"
VERDICT, LOCK = OUT / "paper_1213_verdict.json", OUT / "paper_1213.lock"
START = pd.Timestamp("2026-09-30")            # first session (its entry is 18:00 ET on 2026-09-29)
MARKETS = {"NQ": ("NQ", "^NDX", "MNQ"), "ES": ("ES", "^GSPC", "MES"), "RTY": ("RTY", "^RUT", "M2K")}
MONTH_CODE = {3: "H", 6: "M", 9: "U", 12: "Z"}
FAR = 1e9
DEC_COLS = ["session", "market", "decided_utc", "late", "vix_rank", "idx_close", "idx_ma50", "signal"]
OUT_COLS = ["session", "market", "status", "feed", "entry_time", "entry_px", "exit_time", "exit_px", "gross", "costs",
            "net", "filled_utc"]


def entry_exit(S: pd.Timestamp) -> tuple[pd.Timestamp, pd.Timestamp]:
    """CME session S opens 18:00 ET on the calendar day before S; the paper trade exits 09:25 ET on S."""
    a = (S - pd.Timedelta(days=1) + pd.Timedelta(hours=18)).tz_localize(ET).tz_convert("UTC")
    b = (S + pd.Timedelta(hours=9, minutes=25)).tz_localize(ET).tz_convert("UTC")
    return a, b


def third_friday(y: int, m: int) -> pd.Timestamp:
    first = pd.Timestamp(year=y, month=m, day=1)
    return first + pd.Timedelta(days=(4 - first.dayofweek) % 7 + 14)


def contract(S: pd.Timestamp) -> tuple[int, int]:
    """Quarterly contract held for session S: the nearest one whose expiry (3rd Friday) is more than 8 days after S
    (CME equity-index roll: 8 days before expiry). Entry and exit are always in the SAME contract - no roll gap."""
    y, m = S.year, S.month
    while True:
        if m in MONTH_CODE and S < third_friday(y, m) - pd.Timedelta(days=8):
            return y, m
        m += 1
        if m > 12:
            y, m = y + 1, 1


def contract_ticker(root: str, S: pd.Timestamp) -> str:
    y, m = contract(S)
    return f"{root}{MONTH_CODE[m]}{y % 100:02d}.CME"


def roll_window(S: pd.Timestamp) -> bool:
    """Only for the fallback continuous feed (=F): sessions from 12 days before to 3 days after a quarterly third
    Friday, when that feed may switch contracts inside an overnight hold."""
    if S.month not in MONTH_CODE:
        return False
    tf = third_friday(S.year, S.month)
    return bool(tf - pd.Timedelta(days=12) <= S <= tf + pd.Timedelta(days=3))


def _naive_close(df: pd.DataFrame) -> pd.Series:
    s = df["close"].dropna().sort_index()
    idx = s.index.tz_localize(None) if s.index.tz is not None else s.index
    s = pd.Series(s.to_numpy(float), index=pd.DatetimeIndex(idx).normalize())
    return s[~s.index.duplicated(keep="last")]


def decide(S: pd.Timestamp, vix: pd.DataFrame, idx: pd.DataFrame, now: pd.Timestamp) -> dict | None:
    """Rule 1213 for session S from daily closes dated strictly before S. None if the needed close isn't final yet
    (a daily row counts only after 16:30 ET on its date - Yahoo shows a partial bar during the day)."""
    prev = S - pd.Timedelta(days=1)
    while not nyse_open(pd.DatetimeIndex([prev]))[0]:
        prev -= pd.Timedelta(days=1)                         # the last NYSE day before S must be in the data
    final = (now.tz_convert(ET).tz_localize(None) - pd.Timedelta(hours=16, minutes=30)).normalize()
    v, c = _naive_close(vix), _naive_close(idx)
    v, c = v[(v.index < S) & (v.index <= final)], c[(c.index < S) & (c.index <= final)]
    if not len(v) or not len(c) or v.index[-1] < prev or c.index[-1] < prev:
        return None
    vr = float(_prank(v).iloc[-1])
    ma = float(c.iloc[-50:].mean()) if len(c) >= 50 else np.nan
    sig = bool(np.isfinite(vr) and vr >= 0.8 and np.isfinite(ma) and c.iloc[-1] > ma)
    return {"vix_rank": round(vr, 4), "idx_close": float(c.iloc[-1]), "idx_ma50": round(ma, 4), "signal": sig}


def fill(S: pd.Timestamp, m1: pd.DataFrame, cost_symbol: str) -> dict:
    """Paper fill with the research engine and cost model: market buy at the first bar within 5 min of 18:00 (with
    volume > 0), exit at the bar within 5 min of 09:25. status = filled | no_data."""
    a, b = entry_exit(S)
    p = m1.index.searchsorted(a)
    q = m1.index.searchsorted(b)
    if (p >= len(m1) or m1.index[p] - a > pd.Timedelta(minutes=5) or not m1["volume"].iloc[p] > 0
            or q >= len(m1) or m1.index[q] - b > pd.Timedelta(minutes=5)):
        return {"status": "no_data"}
    sig = frame([{"time": a, "direction": 1, "entry": "market", "stop": -FAR, "target": FAR, "exit_time": b}])
    t = simulate_fast(Market(m1, ExecConfig(qty=1, flat_et="16:44")), sig, ExecutionModel.load(cost_symbol))
    if t.empty or abs(pd.Timestamp(t["exit_time"].iloc[0]) - b) > pd.Timedelta(minutes=5):
        return {"status": "no_data"}
    r = t.iloc[0]
    return {"status": "filled", "entry_time": str(r["entry_time"]), "entry_px": float(r["entry_price"]),
            "exit_time": str(r["exit_time"]), "exit_px": float(r["exit_price"]), "gross": float(r["gross_pnl"]),
            "costs": float(r["costs"]), "net": float(r["net_pnl"])}


def _t(x: np.ndarray) -> float:
    return float(np.sqrt(len(x)) * x.mean() / x.std(ddof=1)) if len(x) > 1 and x.std(ddof=1) > 0 else float("nan")


def evaluate(out: pd.DataFrame, now: pd.Timestamp) -> dict:
    """Frozen decision rule, applied in trade order (session, market). t is computed on NIGHTS (net $ summed over the
    three markets per session: they are highly correlated, so trades are not independent). Early stop: after any
    session that brings the count to >= 30 trades, night-t <= -1 -> DEAD. Final: on the first session that brings the
    count to >= 60 trades: PROMISING if mean net per trade > 0 and night-t >= 1.65, else DEAD. After 24 months with
    fewer than 60 trades: the same bar on what exists."""
    f = out[out["status"] == "filled"].sort_values(["session", "market"])
    res = {"verdict": "RUNNING", "trades": 0, "nights": 0, "net": 0.0, "per_trade": float("nan"), "t_nights": float("nan")}
    n = 0
    for S, g in f.groupby("session", sort=True):
        n += len(g)
        sub = f[f["session"] <= S]
        nights = sub.groupby("session")["net"].sum().to_numpy(float)
        x = sub["net"].to_numpy(float)
        res.update(trades=n, nights=len(nights), net=float(x.sum()), per_trade=float(x.mean()), t_nights=_t(nights),
                   at_session=str(pd.Timestamp(S).date()))
        if n >= 60:
            ok = x.mean() > 0 and res["t_nights"] >= 1.65
            res["verdict"] = "PROMISING (talk to owner)" if ok else "DEAD (60 trades, bar not met)"
            return res
        if n >= 30 and res["t_nights"] <= -1.0:
            res["verdict"] = "DEAD (early stop: night t <= -1 after 30+ trades)"
            return res
    if now.tz_convert(ET).tz_localize(None) >= START + pd.DateOffset(months=24) and n:
        ok = res["per_trade"] > 0 and res["t_nights"] >= 1.65
        res["verdict"] = "PROMISING (talk to owner; 24-month rule)" if ok else "DEAD (24 months, bar not met)"
    return res


def scorecard(dec: pd.DataFrame, out: pd.DataFrame, now: pd.Timestamp) -> str:
    latched = json.loads(VERDICT.read_text()) if VERDICT.exists() else None
    ev = latched or evaluate(out, now)
    if not latched and not ev["verdict"].startswith("RUNNING"):
        VERDICT.write_text(json.dumps({**ev, "latched_utc": now.isoformat(timespec="seconds")}, indent=1))
    nd = int((out["status"] == "no_data").sum()) if len(out) else 0
    lines = [f"Rule 1213 forward paper test - {now:%Y-%m-%d %H:%M} UTC",
             f"sessions decided: {dec['session'].nunique() if len(dec) else 0}; signals: "
             f"{int(dec['signal'].sum()) if len(dec) else 0}; late decisions: {int(dec['late'].sum()) if len(dec) else 0}",
             f"paper trades filled: {ev['trades']} / 60 needed ({ev['nights']} nights); no_data: {nd}; "
             f"net ${ev['net']:,.2f}; ${ev['per_trade'] if ev['trades'] else 0:,.2f}/trade; night t {ev['t_nights']:.2f}",
             f"verdict: {ev['verdict']}" + (f" (latched {latched['latched_utc']}; later trades don't count)" if latched else "")]
    f = out[out["status"] == "filled"] if len(out) else out
    lines += [f"  {m}: {len(g)} trades, net ${g['net'].sum():,.2f}" for m, g in f.groupby("market")] if len(f) else []
    return "\n".join(lines)


def _yahoo(ticker: str, interval: str, period: str) -> pd.DataFrame:
    import yfinance as yf
    last = None
    for attempt in range(3):
        try:
            df = yf.download(ticker, period=period, interval=interval, auto_adjust=False, progress=False,
                             multi_level_index=False, ignore_tz=False)
            if df.empty:
                return pd.DataFrame(columns=["open", "high", "low", "close", "volume"])
            df.columns = [c.lower() for c in df.columns]
            i = pd.DatetimeIndex(df.index)
            if i.tz is None and interval != "1d":
                raise RuntimeError(f"{ticker} {interval}: timestamps came back without a time zone")
            df.index = (i.tz_localize("UTC") if i.tz is None else i.tz_convert("UTC")).rename("ts")
            df = df[~df.index.duplicated(keep="last")]
            return df[["open", "high", "low", "close", "volume"]].astype(float).dropna(subset=["open"])
        except Exception as e:                               # network hiccup / rate limit: retry
            last = e
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"Yahoo failed for {ticker} {interval}: {last}")


def _read(p: Path, cols: list[str]) -> pd.DataFrame:
    if not p.exists() or p.stat().st_size == 0:
        return pd.DataFrame(columns=cols)
    df = pd.read_csv(p)
    df["session"] = pd.to_datetime(df["session"], format="%Y-%m-%d")
    return df


def _append(p: Path, rows: list[dict], cols: list[str]) -> None:
    if rows:
        new = not p.exists() or p.stat().st_size == 0
        df = pd.DataFrame(rows)[cols]
        df["session"] = pd.to_datetime(df["session"]).dt.strftime("%Y-%m-%d")
        df.to_csv(p, mode="a", header=new, index=False)


def main(now: pd.Timestamp | None = None) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        if time.time() - LOCK.stat().st_mtime < 3600:
            print("another run is in progress (lock file) - exiting")
            return
        LOCK.unlink()
        fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    os.close(fd)
    try:
        _run(now or pd.Timestamp.now("UTC"))
    finally:
        LOCK.unlink(missing_ok=True)


def _run(now: pd.Timestamp) -> None:
    dec, out = _read(DECISIONS, DEC_COLS), _read(OUTCOMES, OUT_COLS)
    today = now.tz_convert(ET).tz_localize(None).normalize()
    cand = pd.bdate_range(START, today + pd.Timedelta(days=5))
    cand = list(cand[nyse_open(cand)])        # decide() waits until the close before each session is final
    warnings, new_dec = [], []
    vix = None
    try:
        vix = _yahoo("^VIX", "1d", "3y")
    except RuntimeError as e:
        warnings.append(str(e))
    for mk, (root, idx_t, _) in MARKETS.items():
        idx = None
        try:
            idx = _yahoo(idx_t, "1d", "2y") if vix is not None else None
        except RuntimeError as e:                            # one market failing never blocks the others
            warnings.append(str(e))
        done = set(dec.loc[dec["market"] == mk, "session"]) if len(dec) else set()
        for S in cand:
            if S in done:
                continue
            d = decide(S, vix, idx, now) if idx is not None else None
            if d is None:
                if now - entry_exit(S)[0] > pd.Timedelta(days=2):
                    warnings.append(f"{mk} session {S.date()} still undecided 2+ days after its entry")
                continue
            new_dec.append({"session": S, "market": mk, "decided_utc": now.isoformat(timespec="seconds"),
                            "late": bool(now > entry_exit(S)[0]), **d})
    _append(DECISIONS, new_dec, DEC_COLS)
    dec = _read(DECISIONS, DEC_COLS)
    have = set(zip(out["session"], out["market"])) if len(out) else set()
    todo = dec[dec["signal"].astype(bool)] if len(dec) else dec
    new_out = []
    for mk, (root, _, cost_sym) in MARKETS.items():
        due = [pd.Timestamp(S) for S in todo.loc[todo["market"] == mk, "session"]
               if (pd.Timestamp(S), mk) not in have and now > entry_exit(pd.Timestamp(S))[1] + pd.Timedelta(minutes=10)]
        cache: dict[str, pd.DataFrame] = {}
        for S in due:
            r, feed = {"status": "no_data"}, ""
            for tk in (contract_ticker(root, S), f"{root}=F"):
                if tk.endswith("=F") and roll_window(S):
                    continue                                 # the continuous feed may switch contracts here
                try:
                    cache[tk] = cache[tk] if tk in cache else _yahoo(tk, "1m", "7d")
                except RuntimeError as e:
                    warnings.append(str(e))
                    continue
                if len(cache[tk]):
                    r, feed = fill(S, cache[tk], cost_sym), tk
                    if r["status"] == "filled":
                        break
            if r["status"] == "no_data" and now - entry_exit(S)[1] < pd.Timedelta(days=6):
                continue                                     # data may still arrive; retry next run
            new_out.append({"session": S, "market": mk, "feed": feed, "filled_utc": now.isoformat(timespec="seconds"), **r})
    _append(OUTCOMES, [{c: r.get(c, "") for c in OUT_COLS} for r in new_out], OUT_COLS)
    card = scorecard(_read(DECISIONS, DEC_COLS), _read(OUTCOMES, OUT_COLS), now)
    if warnings:
        card += "\nWARNINGS:\n  " + "\n  ".join(warnings)
    (OUT / "paper_1213_scorecard.txt").write_text(card + "\n")
    print(card)


if __name__ == "__main__":
    main()

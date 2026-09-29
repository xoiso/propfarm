"""Forward PAPER test of Claude's own daily Nasdaq calls (protocol: results/forward/claude_calls_protocol.md).

    python scripts/forward_claude.py      # record new call files, grade finished sessions, print the scorecard

Call files: results/forward/claude_calls/<session>.json, written by a scheduled Claude session before 18:00 ET on the
evening before the session. This script only READS them, APPENDS to its registry / outcome CSVs, and latches the
verdict. Free Yahoo 1-minute data (last 7 days), no orders, no accounts, no money. Run it every weekday evening
(e.g. right after forward_1213.py in the same scheduled task).
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import forward_1213 as F  # noqa: E402  (contracts, Yahoo download, engine fills - same code as the 1213 test)
from propfarm.data.sessions import ET  # noqa: E402
from propfarm.engine.backtest import ExecConfig  # noqa: E402
from propfarm.engine.fast import Market, simulate_fast  # noqa: E402
from propfarm.lab.execution import ExecutionModel  # noqa: E402
from propfarm.strategies.common import frame  # noqa: E402
from propfarm.strategies.rebalance import nyse_open  # noqa: E402

OUT = ROOT / "results" / "forward"
CALLS = OUT / "claude_calls"
REGISTRY, OUTCOMES = OUT / "claude_calls_registry.csv", OUT / "claude_calls_outcomes.csv"
VERDICT, LOCK, CARD = OUT / "claude_calls_verdict.json", OUT / "claude_calls.lock", OUT / "claude_calls_scorecard.txt"
REG_COLS = ["session", "direction", "confidence", "made_utc", "file_utc", "recorded_utc", "late", "valid", "sha256",
            "reason"]
OUT_COLS = ["session", "status", "feed", "direction", "entry_px", "exit_px", "long_net", "call_net", "skill",
            "graded_utc"]
DIRS = {"long": 1, "short": -1, "flat": 0}
FAR = 1e9


def entry_exit(S: pd.Timestamp) -> tuple[pd.Timestamp, pd.Timestamp]:
    """Lucid session S: entry at the 18:00 ET reopen the evening before, exit 16:44 ET on S (UTC timestamps)."""
    a = (S - pd.Timedelta(days=1) + pd.Timedelta(hours=18)).tz_localize(ET).tz_convert("UTC")
    b = (S + pd.Timedelta(hours=16, minutes=44)).tz_localize(ET).tz_convert("UTC")
    return a, b


def parse_call(p: Path) -> dict:
    """Registry row for a call file (first sighting). valid=False with a reason if malformed."""
    raw = p.read_bytes()
    row = {"sha256": hashlib.sha256(raw).hexdigest()[:16],
           "file_utc": pd.Timestamp(os.path.getmtime(p), unit="s", tz="UTC").isoformat(timespec="seconds"),
           "session": p.stem, "direction": "", "confidence": "", "made_utc": "", "valid": False, "late": True,
           "reason": ""}
    try:
        c = json.loads(raw.decode("utf-8"))
        S = pd.Timestamp(c["session"])
        d = str(c["direction"]).lower().strip()
        conf = int(c["confidence"])
        made = pd.Timestamp(c["made_utc"])
        made = made.tz_localize("UTC") if made.tz is None else made.tz_convert("UTC")
        if S.strftime("%Y-%m-%d") != p.stem or d not in DIRS or not 1 <= conf <= 5:
            raise ValueError("session/direction/confidence out of range")
        if not nyse_open(pd.DatetimeIndex([S]))[0]:
            raise ValueError("not an NYSE session")
        a, _ = entry_exit(S)
        row.update(direction=d, confidence=conf, made_utc=made.isoformat(timespec="seconds"), valid=True,
                   late=bool(made >= a or pd.Timestamp(row["file_utc"]) >= a),
                   reason=str(c.get("reason", ""))[:300].replace("\n", " "))
    except Exception as e:                                   # malformed file: recorded, never graded
        row["reason"] = f"INVALID: {e}"[:300]
    return row


def fill_dir(S: pd.Timestamp, m1: pd.DataFrame, direction: int) -> dict:
    """Paper trade 1 MNQ in `direction` for session S with the research engine and costs. status filled | no_data."""
    a, b = entry_exit(S)
    p = m1.index.searchsorted(a)
    if p >= len(m1) or m1.index[p] - a > pd.Timedelta(minutes=5) or not m1["volume"].iloc[p] > 0:
        return {"status": "no_data"}
    q = m1.index.searchsorted(b)
    if q >= len(m1) or m1.index[q] - b > pd.Timedelta(minutes=5):   # early close: last bar of S's afternoon
        last = m1.index[max(q - 1, 0)]
        noon = (S + pd.Timedelta(hours=12)).tz_localize(ET).tz_convert("UTC")
        if q == 0 or last < noon or last > b:
            return {"status": "no_data"}
        b = last
    sig = frame([{"time": a, "direction": direction, "entry": "market", "stop": -FAR * direction,
                  "target": FAR * direction, "exit_time": b}])
    t = simulate_fast(Market(m1, ExecConfig(qty=1, flat_et="16:44")), sig, ExecutionModel.load("MNQ"))
    if t.empty or abs(pd.Timestamp(t["exit_time"].iloc[0]) - b) > pd.Timedelta(minutes=5):
        return {"status": "no_data"}
    r = t.iloc[0]
    return {"status": "filled", "entry_px": float(r["entry_price"]), "exit_px": float(r["exit_price"]),
            "net": float(r["net_pnl"])}


def grade(S: pd.Timestamp, direction: str, m1: pd.DataFrame) -> dict:
    lg = fill_dir(S, m1, 1)
    if lg["status"] != "filled":
        return {"status": "no_data"}
    d = DIRS[direction]
    if d == 0:
        call = 0.0
    elif d == 1:
        call = lg["net"]
    else:
        sh = fill_dir(S, m1, -1)
        if sh["status"] != "filled":
            return {"status": "no_data"}
        call = sh["net"]
    return {"status": "filled", "entry_px": lg["entry_px"], "exit_px": lg["exit_px"], "long_net": lg["net"],
            "call_net": call, "skill": call - lg["net"]}


def _t(x: np.ndarray) -> float:
    return float(np.sqrt(len(x)) * x.mean() / x.std(ddof=1)) if len(x) > 1 and x.std(ddof=1) > 0 else float("nan")


def evaluate(out: pd.DataFrame) -> dict:
    """Frozen rule, applied in session order: early stop after >= 30 calls if skill t <= -1; decision at 60
    (PROMISING if mean skill > 0 and t >= 1.65, else NO EVIDENCE); PROMISING goes on to 120 (CONFIRMED if t >= 2)."""
    f = out[out["status"] == "filled"].sort_values("session") if len(out) else out
    res = {"verdict": "RUNNING", "calls": 0, "skill_mean": float("nan"), "skill_t": float("nan"),
           "call_net": 0.0, "long_net": 0.0}
    stage = None
    for n in range(1, len(f) + 1):
        s = f["skill"].to_numpy(float)[:n]
        res.update(calls=n, skill_mean=float(s.mean()), skill_t=_t(s), call_net=float(f["call_net"].iloc[:n].sum()),
                   long_net=float(f["long_net"].iloc[:n].sum()), at_session=str(pd.Timestamp(f["session"].iloc[n - 1]).date()))
        if stage is None:
            if n >= 30 and res["skill_t"] <= -1.0:
                res["verdict"] = "NO SKILL (early stop: skill t <= -1 after 30+ calls)"
                return res
            if n >= 60:
                if s.mean() > 0 and res["skill_t"] >= 1.65:
                    stage, res["verdict"] = "promising", "PROMISING at 60 calls (running to 120)"
                else:
                    res["verdict"] = "NO EVIDENCE OF SKILL (60 calls, bar not met)"
                    return res
        elif n >= 120:
            res["verdict"] = ("FORWARD-CONFIRMED (120 calls, skill t >= 2) - take to the owner"
                              if res["skill_t"] >= 2.0 else "NOT CONFIRMED (120 calls, skill t < 2)")
            return res
    return res


def scorecard(reg: pd.DataFrame, out: pd.DataFrame, now: pd.Timestamp) -> str:
    latched = json.loads(VERDICT.read_text()) if VERDICT.exists() else None
    ev = latched or evaluate(out)
    final = not ev["verdict"].startswith(("RUNNING", "PROMISING"))
    if not latched and final:
        VERDICT.write_text(json.dumps({**ev, "latched_utc": now.isoformat(timespec="seconds")}, indent=1))
    v = reg["valid"].astype(str) == "True" if len(reg) else pd.Series(dtype=bool)
    late = reg["late"].astype(str) == "True" if len(reg) else pd.Series(dtype=bool)
    lines = [f"Claude calls forward paper test - {now:%Y-%m-%d %H:%M} UTC",
             f"call files recorded: {len(reg)}; valid on time: {int((v & ~late).sum())}; late: {int((v & late).sum())}"
             f"; invalid: {int((~v).sum())}",
             f"graded: {ev['calls']} / 60; call net ${ev['call_net']:,.2f} vs always-long ${ev['long_net']:,.2f}; "
             f"skill ${ev['skill_mean'] if ev['calls'] else 0:,.2f}/call, t {ev['skill_t']:.2f}",
             f"verdict: {ev['verdict']}" + (f" (latched {latched['latched_utc']})" if latched else "")]
    f = out[out["status"] == "filled"] if len(out) else out
    if len(f):
        for d, g in f.groupby("direction"):
            hit = (np.sign(g["call_net"]) > 0).mean() if d != "flat" else float("nan")
            lines.append(f"  {d}: {len(g)} calls, net ${g['call_net'].sum():,.2f}, skill ${g['skill'].sum():,.2f}, "
                         f"win rate {hit:.0%}" if d != "flat" else f"  flat: {len(g)} calls, skill ${g['skill'].sum():,.2f}")
        conf = reg.set_index("session")["confidence"]
        by = f.assign(conf=f["session"].map(conf)).groupby("conf")["skill"].agg(["count", "mean"])
        lines += [f"  confidence {c}: {int(r['count'])} calls, skill ${r['mean']:,.2f}/call" for c, r in by.iterrows()]
    return "\n".join(lines)


def _read(p: Path, cols: list[str]) -> pd.DataFrame:
    if not p.exists() or p.stat().st_size == 0:
        return pd.DataFrame(columns=cols)
    return pd.read_csv(p, dtype={"session": str})


def _append(p: Path, rows: list[dict], cols: list[str]) -> None:
    if rows:
        new = not p.exists() or p.stat().st_size == 0
        pd.DataFrame(rows)[cols].to_csv(p, mode="a", header=new, index=False)


def _run(now: pd.Timestamp) -> None:
    CALLS.mkdir(parents=True, exist_ok=True)
    reg, out = _read(REGISTRY, REG_COLS), _read(OUTCOMES, OUT_COLS)
    seen = set(reg["session"]) if len(reg) else set()
    new = []
    for p in sorted(CALLS.glob("*.json")):
        if p.stem in seen:
            continue
        new.append({**parse_call(p), "recorded_utc": now.isoformat(timespec="seconds")})
    _append(REGISTRY, new, REG_COLS)
    reg = _read(REGISTRY, REG_COLS)
    warnings = [f"call file {r['session']} changed after it was recorded (first version kept)"
                for _, r in reg.iterrows() if (CALLS / f"{r['session']}.json").exists()
                and hashlib.sha256((CALLS / f"{r['session']}.json").read_bytes()).hexdigest()[:16] != r["sha256"]]
    ok = reg[(reg["valid"].astype(str) == "True") & (reg["late"].astype(str) != "True")] if len(reg) else reg
    graded = set(out["session"]) if len(out) else set()
    cache: dict[str, pd.DataFrame] = {}
    rows = []
    for _, r in ok.iterrows():
        S = pd.Timestamp(r["session"])
        if r["session"] in graded or now <= entry_exit(S)[1] + pd.Timedelta(minutes=10):
            continue
        res, feed = {"status": "no_data"}, ""
        for tk in (F.contract_ticker("NQ", S), "NQ=F"):
            if tk.endswith("=F") and F.roll_window(S):
                continue
            try:
                cache[tk] = cache[tk] if tk in cache else F._yahoo(tk, "1m", "7d")
            except RuntimeError as e:
                warnings.append(str(e))
                continue
            if len(cache[tk]):
                res, feed = grade(S, r["direction"], cache[tk]), tk
                if res["status"] == "filled":
                    break
        if res["status"] == "no_data" and now - entry_exit(S)[1] < pd.Timedelta(days=6):
            continue                                         # Yahoo keeps 7 days of 1m data; retry next run
        rows.append({"session": r["session"], "feed": feed, "direction": r["direction"],
                     "graded_utc": now.isoformat(timespec="seconds"), **res})
    _append(OUTCOMES, [{c: x.get(c, "") for c in OUT_COLS} for x in rows], OUT_COLS)
    card = scorecard(reg, _read(OUTCOMES, OUT_COLS), now)
    if warnings:
        card += "\nWARNINGS:\n  " + "\n  ".join(warnings)
    CARD.write_text(card + "\n")
    print(card)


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


if __name__ == "__main__":
    main()

"""Fetch -> (continuous) -> validate -> resample -> store."""
from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd
import yaml

from . import sources, store
from .continuous import build_continuous
from .resample import resample
from .validate import DataValidationError, validate_or_raise

log = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[2]
CFG = yaml.safe_load((ROOT / "config" / "data.yaml").read_text())
INSTR = yaml.safe_load((ROOT / "config" / "instruments.yaml").read_text())
TFS = CFG["timeframes"]
BAR_MIN = {"1m": 1, "5m": 5, "15m": 15, "1h": 60}


def ingest(df: pd.DataFrame, symbol: str, kind: str, timeframes=TFS, base: str = "1m") -> list[str]:
    """Validate the base series, then resample and store every timeframe. Fails fast on bad data."""
    reports = [str(validate_or_raise(df, symbol, kind=kind, bar_minutes=BAR_MIN.get(base, 1),
                                     verified_rolls=df.attrs.get("verified_rolls")))]
    order = list(BAR_MIN) + ["1d"]
    for tf in timeframes:
        if order.index(tf) < order.index(base):
            continue
        out = df if tf == base else resample(df, tf)
        store.write(out, symbol, tf)
    return reports


RAW = ROOT / "data" / "raw"
ROLL_RESID_MAX_PTS = 2.0   # continuous move across a roll bar must match the new contract's own move within this


def raw_chunks(symbol: str, root: Path | None = None) -> list[Path]:
    """Every raw contract download for a symbol (each paid download is kept forever as its own chunk)."""
    r = root or RAW
    legacy = r / f"{symbol}_contracts_1m.parquet"            # first download (2025-09 -> 2026-09)
    return ([legacy] if legacy.exists() else []) + sorted((r / symbol).glob("*.parquet"))


def rebuild(symbol: str, root: Path | None = None) -> list[str]:
    """Rebuild the continuous series and all timeframes from ALL raw chunks. No API calls, no cost.
    Rolls/back-adjustment are recomputed across the whole history. If validation fails nothing is overwritten."""
    chunks = raw_chunks(symbol, root)
    if not chunks:
        raise FileNotFoundError(f"No raw downloads for {symbol}")
    raw = pd.concat([pd.read_parquet(c) for c in chunks])
    raw.index.name = "ts"
    raw = (raw.reset_index().drop_duplicates(["ts", "symbol"], keep="last").set_index("ts").sort_index())
    cont = build_continuous(raw, symbol)
    resid = cont.attrs.get("roll_resid", [])
    worst = max((abs(r) for _, r in resid), default=0.0)
    if worst > ROLL_RESID_MAX_PTS:
        bad = [(str(t), round(r, 2)) for t, r in resid if abs(r) > ROLL_RESID_MAX_PTS]
        raise DataValidationError(f"{symbol}: back-adjustment off at {len(bad)} roll(s) {bad[:5]} - not stored")
    cont.attrs["verified_rolls"] = [t for t, _ in resid]           # every roll passed the exact check above
    rolls = "\n".join(f"  roll {d.date()} {o}->{n} adj {a:+.2f}" for d, o, n, a in cont.attrs["rolls"])
    rep = ingest(cont, symbol, "futures")
    store.write_meta({"verified_rolls": [str(t) for t in cont.attrs["verified_rolls"]]}, symbol)
    return (rep + [f"  built from {len(chunks)} raw download(s)",
            f"  roll adjustment check: {len(resid)} rolls, worst residual {worst:.2f} pts (limit {ROLL_RESID_MAX_PTS})"]
            + ([rolls] if rolls else []))


def research_copy(name: str, src: str) -> list[str]:
    """Store `src`'s continuous series under a research name that is costed as the micro (ES -> ESX traded as MES,
    RTY -> RTYX as M2K; aliases in config/instruments.yaml + execution.yaml). Mini and micro quote the same index
    points, so point moves are exact. Uses stored data only: free. Validated like any other series."""
    df = store.read(src, "1m")
    meta = store.read_meta(src)
    df.attrs["verified_rolls"] = meta.get("verified_rolls")
    rep = ingest(df, name, "futures")
    store.write_meta(meta, name)
    return rep + [f"  {name} = copy of {src} ({len(df):,} 1m bars), costed per its alias"]


def splice(name: str, older: str, newer: str) -> list[str]:
    """Longer research history: the `older` continuous series up to where `newer` begins, shifted onto `newer`'s
    back-adjusted price scale (e.g. NQ 2010-2019 + MNQ 2019-2026 -> MNQX). NQ and MNQ are the same Nasdaq-100 futures
    in different sizes; index-point prices are equal, so point moves stay exact. The join must be between contracts of
    the same expiry (NQM9 -> MNQM9). Uses stored series only: free. Validated like any other series before storing."""
    o, n = store.read(older, "1m"), store.read(newer, "1m")
    o = o[o.index < n.index[0]]
    c_old, c_new = str(o["contract"].iloc[-1]), str(n["contract"].iloc[0])
    if c_old[len(older):] != c_new[len(newer):]:
        raise DataValidationError(f"splice {older}->{newer}: join contracts {c_old} vs {c_new} differ in expiry")
    off = float(n["adj"].iloc[0]) - float(o["adj"].iloc[-1])
    o = o.copy()
    for c in ("open", "high", "low", "close", "adj"):
        o[c] = o[c] + off
    out = pd.concat([o, n])
    out["roll"] = out["contract"] != out["contract"].shift()
    out.iloc[0, out.columns.get_loc("roll")] = False
    ver = (store.read_meta(older).get("verified_rolls") or []) + (store.read_meta(newer).get("verified_rolls") or [])
    out.attrs["verified_rolls"] = ver or None
    rep = ingest(out, name, "futures")
    return rep + [f"  spliced {older} {o.index[0]:%Y-%m-%d}..{o.index[-1]:%Y-%m-%d} ({c_old}) onto {newer} from "
                  f"{n.index[0]:%Y-%m-%d} ({c_new}); offset {off:+.2f} pts"]


def futures_databento(symbol: str, start: str, end: str, max_cost: float = 25.0, approve=None,
                      root: Path | None = None) -> list[str]:
    parent = INSTR["futures"][symbol]["databento"]
    raw_new = sources.databento_futures(parent, start, end, CFG["futures"]["dataset"], max_cost, approve)
    chunk = (root or RAW) / symbol / f"{start}_{end}.parquet"
    chunk.parent.mkdir(parents=True, exist_ok=True)
    raw_new.to_parquet(chunk)          # saved BEFORE anything can fail: paid data is never lost
    return rebuild(symbol, root)


def futures_yahoo(symbol: str) -> list[str]:
    """Quick-look only: Yahoo front month is unadjusted and intraday history is short."""
    ticker = INSTR["futures"][symbol]["yahoo"]
    out = []
    for tf in TFS:
        df = sources.yahoo(ticker, tf)
        if tf == "1d":
            store.write(df, symbol, tf)
            continue
        out.append(str(validate_or_raise(df, f"{symbol} {tf} (yahoo, unadjusted)", kind="futures",
                                         bar_minutes=BAR_MIN[tf], min_coverage=0.5)))
        store.write(df, symbol, tf)
    return out


def crypto(symbol: str, start: str, end: str) -> list[str]:
    ex = INSTR["crypto"][symbol]["exchange"]
    df = sources.ccxt_ohlcv(symbol, start, end, ex)
    return ingest(df, symbol, "crypto")


def equities(symbol: str, start: str, end: str) -> list[str]:
    if symbol in CFG["regime"]["yahoo"]:
        raise ValueError(f"{symbol} is stored as a Yahoo regime series (config/data.yaml regime); refusing to overwrite it")
    df = sources.alpaca_bars(symbol, start, end)
    return ingest(df, symbol, "equities")


REGIME_SOURCE = "yahoo_regime"


def regime() -> list[str]:
    """Free daily signal series (never traded). Dividend-adjusted so ETF returns are total returns. A Yahoo daily
    row dated D is that day's 16:00 ET close: usable from the CME session that opens at 18:00 ET on D."""
    out = []
    for name, ticker in CFG["regime"]["yahoo"].items():
        df = sources.yahoo(ticker, "1d", adjust=True)
        store.write(df, name, "1d")
        store.write_meta({"source": REGIME_SOURCE, "ticker": ticker, "adjusted": True, "rows": len(df),
                          "first": str(df.index[0].date()), "last": str(df.index[-1].date())}, name)
        out.append(f"regime {name} ({ticker}) 1d stored: {len(df)} days {df.index[0]:%Y-%m-%d} -> {df.index[-1]:%Y-%m-%d}")
    return out

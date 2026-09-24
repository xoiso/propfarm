"""Fetch -> (continuous) -> validate -> resample -> store."""
from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd
import yaml

from . import sources, store
from .continuous import build_continuous
from .resample import resample
from .validate import validate_or_raise

log = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[2]
CFG = yaml.safe_load((ROOT / "config" / "data.yaml").read_text())
INSTR = yaml.safe_load((ROOT / "config" / "instruments.yaml").read_text())
TFS = CFG["timeframes"]
BAR_MIN = {"1m": 1, "5m": 5, "15m": 15, "1h": 60}


def ingest(df: pd.DataFrame, symbol: str, kind: str, timeframes=TFS, base: str = "1m") -> list[str]:
    """Validate the base series, then resample and store every timeframe. Fails fast on bad data."""
    reports = [str(validate_or_raise(df, symbol, kind=kind, bar_minutes=BAR_MIN.get(base, 1)))]
    order = list(BAR_MIN) + ["1d"]
    for tf in timeframes:
        if order.index(tf) < order.index(base):
            continue
        out = df if tf == base else resample(df, tf)
        store.write(out, symbol, tf)
    return reports


def futures_databento(symbol: str, start: str, end: str, max_cost: float = 25.0, approve=None) -> list[str]:
    parent = INSTR["futures"][symbol]["databento"]
    raw = sources.databento_futures(parent, start, end, CFG["futures"]["dataset"], max_cost, approve)
    (ROOT / "data" / "raw").mkdir(parents=True, exist_ok=True)
    raw.to_parquet(ROOT / "data" / "raw" / f"{symbol}_contracts_1m.parquet")
    cont = build_continuous(raw, symbol)
    rolls = "\n".join(f"  roll {d.date()} {o}->{n} adj {a:+.2f}" for d, o, n, a in cont.attrs["rolls"])
    return ingest(cont, symbol, "futures") + ([rolls] if rolls else [])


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
    df = sources.alpaca_bars(symbol, start, end)
    return ingest(df, symbol, "equities")


def regime() -> list[str]:
    out = []
    for name, ticker in CFG["regime"]["yahoo"].items():
        store.write(sources.yahoo(ticker, "1d"), name, "1d")
        out.append(f"regime {name} ({ticker}) 1d stored")
    return out

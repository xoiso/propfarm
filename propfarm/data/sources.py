"""Vendor fetchers. Each returns a UTC-indexed frame with open/high/low/close/volume (+ symbol for raw futures).

Source limits worth knowing:
- Databento (GLBX.MDP3): full history of every CME contract. Paid per GB; OHLCV-1m for one root is cheap.
  Always call estimate_cost() first; fetch refuses to spend above max_cost_usd.
- Yahoo: continuous, UNADJUSTED front month (NQ=F). 1m = last ~30 days, 5m/15m = last 60 days, 1h = ~730 days.
- CCXT: exchange spot/perp candles, full history, free.
- Alpaca: US equities 1m, multi-year, free with API keys (IEX feed).
"""
from __future__ import annotations

import logging
import os
import time

import pandas as pd

log = logging.getLogger(__name__)
OHLCV = ["open", "high", "low", "close", "volume"]


# ---------------- Databento (futures, primary) ----------------
def _windows_user_env(name: str) -> str | None:
    """Read a persisted user variable (set via setx / `main.py setup key`) even if this shell predates it."""
    if os.name != "nt":
        return None
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
            return winreg.QueryValueEx(k, name)[0] or None
    except OSError:
        return None


def databento_key() -> str | None:
    return os.environ.get("DATABENTO_API_KEY") or _windows_user_env("DATABENTO_API_KEY")


def _db_client():
    import databento as db
    key = databento_key()
    if not key:
        raise RuntimeError("No Databento key. Run: python main.py setup key")
    return db.Historical(key)


def databento_cost(parent: str, start: str, end: str, dataset: str = "GLBX.MDP3", schema: str = "ohlcv-1m") -> float:
    """Free price quote (metadata.get_cost) - nothing is downloaded or billed."""
    return float(_db_client().metadata.get_cost(dataset=dataset, symbols=[parent], stype_in="parent",
                                                schema=schema, start=start, end=end))


def databento_raw(parent: str, start: str, end: str, dataset: str, schema: str) -> pd.DataFrame:
    """Any Databento schema, vendor frame as-is (index = receive time, UTC). Only after the owner approved the cost."""
    store = _db_client().timeseries.get_range(dataset=dataset, symbols=[parent], stype_in="parent",
                                              schema=schema, start=start, end=end)
    df = store.to_df()
    df.index = pd.DatetimeIndex(df.index).tz_convert("UTC")
    if "ts_recv" not in df.columns:
        df["ts_recv"] = df.index
    return df


def databento_trades(parent: str, start: str, end: str, dataset: str = "GLBX.MDP3") -> pd.DataFrame:
    """Every trade of every contract of a root, with the aggressor side. Only call after the owner approved the
    cost (see propfarm.data.orderflow.fetch_trades). Returns index ts (UTC, exchange time), symbol, price, size, side."""
    store = _db_client().timeseries.get_range(dataset=dataset, symbols=[parent], stype_in="parent",
                                              schema="trades", start=start, end=end)
    df = store.to_df()
    ts = pd.DatetimeIndex(df["ts_event"] if "ts_event" in df else df.index).tz_convert("UTC")
    out = pd.DataFrame({"symbol": df["symbol"].astype(str).to_numpy(), "price": df["price"].astype(float).to_numpy(),
                        "size": df["size"].astype("int32").to_numpy(), "side": df["side"].astype(str).to_numpy()},
                       index=ts.rename("ts"))
    return out.sort_index()


def databento_futures(parent: str, start: str, end: str, dataset: str = "GLBX.MDP3",
                      max_cost_usd: float = 25.0, approve=None) -> pd.DataFrame:
    """All contracts of a root (e.g. 'MNQ.FUT'), 1m bars. Feed to continuous.build_continuous.

    OWNER RULE: nothing that can cost money runs without Iso's explicit approval. `approve(cost)` must
    return True (the CLI asks him to type 'yes'); there is no default approval.
    """
    cost = databento_cost(parent, start, end, dataset)
    log.info("Databento cost estimate %s %s->%s: $%.2f", parent, start, end, cost)
    if cost > max_cost_usd:
        raise RuntimeError(f"Estimated cost ${cost:.2f} exceeds max_cost_usd=${max_cost_usd}. Raise --max-cost to proceed.")
    if approve is None or not approve(cost):
        raise RuntimeError(f"Download not approved (estimate ${cost:.2f}). Nothing was downloaded or billed.")
    store = _db_client().timeseries.get_range(dataset=dataset, symbols=[parent], stype_in="parent",
                                              schema="ohlcv-1m", start=start, end=end)
    df = store.to_df()
    df.index = pd.DatetimeIndex(df.index).tz_convert("UTC")
    df.index.name = "ts"
    return df[["symbol", *OHLCV]].sort_index()


# ---------------- Yahoo (quick look / regime) ----------------
YAHOO_MAX = {"1m": "7d", "5m": "60d", "15m": "60d", "1h": "730d", "1d": "max"}


def yahoo(ticker: str, timeframe: str, period: str | None = None, adjust: bool = False) -> pd.DataFrame:
    """adjust=True: dividend/split-adjusted OHLC (needed for ETF returns - TLT/IEF pay monthly, SPY quarterly)."""
    import yfinance as yf
    interval = {"1h": "60m"}.get(timeframe, timeframe)
    df = yf.download(ticker, period=period or YAHOO_MAX[timeframe], interval=interval,
                     auto_adjust=adjust, progress=False, multi_level_index=False)
    if df.empty:
        raise RuntimeError(f"Yahoo returned no data for {ticker} {timeframe}")
    df.columns = [c.lower() for c in df.columns]
    idx = pd.DatetimeIndex(df.index)
    df.index = (idx.tz_localize("UTC") if idx.tz is None else idx.tz_convert("UTC")).rename("ts")
    return df[OHLCV].astype(float).dropna(subset=["open"])


# ---------------- CCXT (crypto) ----------------
def ccxt_ohlcv(symbol: str, start: str, end: str, exchange: str = "binance", timeframe: str = "1m") -> pd.DataFrame:
    import ccxt
    ex = getattr(ccxt, exchange)({"enableRateLimit": True})
    since, stop = int(pd.Timestamp(start, tz="UTC").timestamp() * 1000), int(pd.Timestamp(end, tz="UTC").timestamp() * 1000)
    rows: list[list] = []
    while since < stop:
        batch = ex.fetch_ohlcv(symbol, timeframe, since=since, limit=1000)
        if not batch:
            break
        rows += batch
        since = batch[-1][0] + 1
        if len(batch) < 2:
            break
    df = pd.DataFrame(rows, columns=["ts", *OHLCV]).drop_duplicates("ts")
    df.index = pd.to_datetime(df.pop("ts"), unit="ms", utc=True)
    return df[df.index < pd.Timestamp(end, tz="UTC")].astype(float)


def ccxt_funding(symbol: str, start: str, end: str, exchange: str = "binanceusdm") -> pd.Series:
    """Perp funding-rate history (decimal per settlement). symbol like 'BTC/USDT:USDT'."""
    import ccxt
    ex = getattr(ccxt, exchange)({"enableRateLimit": True})
    since, stop = int(pd.Timestamp(start, tz="UTC").timestamp() * 1000), int(pd.Timestamp(end, tz="UTC").timestamp() * 1000)
    out = []
    while since < stop:
        batch = ex.fetch_funding_rate_history(symbol, since=since, limit=1000)
        if not batch:
            break
        out += batch
        since = batch[-1]["timestamp"] + 1
    s = pd.Series({pd.Timestamp(b["timestamp"], unit="ms", tz="UTC"): b["fundingRate"] for b in out}, name="funding")
    return s.sort_index()


# ---------------- Alpaca (equities 1m) ----------------
def alpaca_bars(symbol: str, start: str, end: str, timeframe: str = "1Min") -> pd.DataFrame:
    import requests
    key, sec = os.environ.get("ALPACA_API_KEY"), os.environ.get("ALPACA_API_SECRET")
    if not (key and sec):
        raise RuntimeError("Set ALPACA_API_KEY and ALPACA_API_SECRET")
    url = f"https://data.alpaca.markets/v2/stocks/{symbol}/bars"
    params = {"timeframe": timeframe, "start": start, "end": end, "limit": 10000, "adjustment": "all", "feed": "iex"}
    rows, token = [], None
    while True:
        if token:
            params["page_token"] = token
        r = requests.get(url, params=params, headers={"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": sec}, timeout=30)
        r.raise_for_status()
        j = r.json()
        rows += j.get("bars") or []
        token = j.get("next_page_token")
        if not token:
            break
        time.sleep(0.3)
    df = pd.DataFrame(rows).rename(columns={"t": "ts", "o": "open", "h": "high", "l": "low", "c": "close", "v": "volume"})
    df.index = pd.to_datetime(df.pop("ts"), utc=True)
    return df[OHLCV].astype(float)


# ---------------- CSV import (TradingView / NinjaTrader / any export) ----------------
def csv_file(path: str, tz: str = "UTC") -> pd.DataFrame:
    """Accepts columns time|timestamp|date(+time), open, high, low, close, [volume]. Unix seconds or datetime strings."""
    df = pd.read_csv(path)
    df.columns = [c.strip().lower() for c in df.columns]
    if "date" in df and "time" in df:
        t = pd.to_datetime(df.pop("date").astype(str) + " " + df.pop("time").astype(str))
    else:
        col = next(c for c in ("time", "timestamp", "datetime", "date") if c in df)
        raw = df.pop(col)
        t = pd.to_datetime(raw, unit="s") if pd.api.types.is_numeric_dtype(raw) else pd.to_datetime(raw)
    idx = pd.DatetimeIndex(t)
    df.index = (idx.tz_localize(tz) if idx.tz is None else idx).tz_convert("UTC").rename("ts")
    if "volume" not in df:
        df["volume"] = 0.0
    return df[OHLCV].astype(float).sort_index()

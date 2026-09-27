"""Order flow from Databento TRADES (every trade with its aggressor side) -> 1-minute flow bars per contract.

Money rules (owner): quotes are free; a download is approved once for its total, charged month by month, and each
raw month is saved to data/raw/<SYM>_trades/ BEFORE anything else - paid data is never lost, and a month already on
disk is never requested (or paid for) again. The CLI blocks anything that would reach the bank card.

Flow bar columns (per minute, per contract): buy_vol / sell_vol (contracts traded by buy / sell AGGRESSORS),
n_buy / n_sell (number of aggressive trades), big_buy_vol / big_sell_vol (trades of >= big_lot contracts),
n_trades. Databento `side` for trades is the aggressor: 'B' buy, 'A' sell, 'N' unknown.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from . import sources, store
from .continuous import outrights
from .validate import DataValidationError

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
CFG = yaml.safe_load((ROOT / "config" / "data.yaml").read_text())
INSTR = yaml.safe_load((ROOT / "config" / "instruments.yaml").read_text())


def expiry(contracts: pd.Series) -> pd.Series:
    """'MNQU5' / 'NQU5' -> 'U5' (month code + year digits)."""
    return contracts.astype(str).str.extract(r"([FGHJKMNQUVXZ]\d{1,2})$", expand=False).fillna("?").to_numpy()


def month_windows(start: str, end: str) -> list[tuple[str, str]]:
    s, e = pd.Timestamp(start), pd.Timestamp(end)
    edges = [s] + [d for d in pd.date_range(s, e, freq="MS") if s < d < e] + [e]
    return [(a.strftime("%Y-%m-%d"), b.strftime("%Y-%m-%d")) for a, b in zip(edges[:-1], edges[1:])]


def raw_dir(symbol: str, root: Path | None = None) -> Path:
    return (root or RAW) / f"{symbol}_trades"


def big_lot(symbol: str) -> int:
    return int((CFG.get("orderflow") or {}).get(symbol, {}).get("big_lot", 10))


def fetch_trades(symbol: str, start: str, end: str, approve, max_cost: float = 25.0, record=None,
                 root: Path | None = None) -> list[str]:
    """Download trades month by month. `approve(total_cost)` must return True (the owner typed 'yes');
    `record(cost, note)` books each month's spend as it completes."""
    parent = INSTR["futures"][symbol]["databento"]
    dataset = CFG["futures"]["dataset"]
    todo = [(a, b) for a, b in month_windows(start, end) if not (raw_dir(symbol, root) / f"{a}_{b}.parquet").exists()]
    if not todo:
        return [f"{symbol} trades {start}->{end}: every month already on disk, nothing to download (no charge)"]
    costs = [sources.databento_cost(parent, a, b, dataset, schema="trades") for a, b in todo]
    total = float(sum(costs))
    if total > max_cost:
        raise RuntimeError(f"Estimated cost ${total:.2f} exceeds --max-cost ${max_cost:.2f}. Nothing downloaded.")
    if not approve(total):
        raise RuntimeError(f"Download not approved (estimate ${total:.2f}). Nothing was downloaded or billed.")
    out = []
    raw_dir(symbol, root).mkdir(parents=True, exist_ok=True)
    for (a, b), c in zip(todo, costs):
        df = sources.databento_trades(parent, a, b, dataset)
        df.to_parquet(raw_dir(symbol, root) / f"{a}_{b}.parquet")        # saved BEFORE anything can fail
        if record:
            record(c, f"{symbol} trades {a}->{b}")
        out.append(f"  {symbol} trades {a}->{b}: {len(df):,} trades saved (${c:.2f})")
    return out


def flow_bars(trades: pd.DataFrame, big: int) -> pd.DataFrame:
    """trades: index ts (UTC), columns symbol, price, size, side -> per (minute, symbol) flow bar."""
    t = trades
    minute = t.index.floor("1min")
    buy, sell = (t["side"] == "B").to_numpy(), (t["side"] == "A").to_numpy()
    size = t["size"].to_numpy(float)
    big_m = size >= big
    df = pd.DataFrame({"buy_vol": size * buy, "sell_vol": size * sell, "n_buy": buy.astype(int),
                       "n_sell": sell.astype(int), "big_buy_vol": size * (buy & big_m),
                       "big_sell_vol": size * (sell & big_m), "n_trades": 1},
                      index=pd.MultiIndex.from_arrays([minute, t["symbol"].to_numpy()], names=["ts", "symbol"]))
    return df.groupby(level=["ts", "symbol"]).sum()


def build_flow(symbol: str, price_symbol: str | None = None, root: Path | None = None) -> list[str]:
    """Aggregate every raw trades month of `symbol` into 1m flow bars of the FRONT contract (the contract our
    continuous price series holds that minute; outright contracts only), and store them as <symbol>_FLOW. Free."""
    files = sorted(raw_dir(symbol, root).glob("*.parquet"))
    if not files:
        raise FileNotFoundError(f"No raw trades for {symbol}")
    parts = []
    for f in files:
        t = pd.read_parquet(f)
        t = outrights(t, symbol)
        parts.append(flow_bars(t, big_lot(symbol)))
    fb = pd.concat(parts).groupby(level=["ts", "symbol"]).sum()
    front = store.read(price_symbol or symbol, "1m")["contract"]
    front = front[(front.index >= fb.index.get_level_values("ts").min()) &
                  (front.index <= fb.index.get_level_values("ts").max())]
    # the price series may hold another root of the same index (MNQ/NQ): match contracts by expiry (U5, Z5, ...)
    key = pd.MultiIndex.from_arrays([front.index, symbol + expiry(front)], names=["ts", "symbol"])
    flow = fb.reindex(key).droplevel("symbol")
    have = flow["n_trades"].notna()
    flow = flow[have].astype(float)
    flow["delta"] = flow["buy_vol"] - flow["sell_vol"]
    store.write(flow, f"{symbol}_FLOW", "1m")
    return [f"[OK] {symbol}_FLOW: {len(flow):,} one-minute flow bars {flow.index.min()} -> {flow.index.max()} "
            f"from {len(files)} month(s); front-contract coverage {have.mean():.1%} of price bars in range"]


# ------------------------------------------------------------------ top-of-book snapshots (bbo-1m)
def year_windows(start: str, end: str) -> list[tuple[str, str]]:
    s, e = pd.Timestamp(start), pd.Timestamp(end)
    edges = [s] + [d for d in pd.date_range(s, e, freq="YS") if s < d < e] + [e]
    return [(a.strftime("%Y-%m-%d"), b.strftime("%Y-%m-%d")) for a, b in zip(edges[:-1], edges[1:])]


def fetch_bbo(symbol: str, start: str, end: str, approve, max_cost: float = 25.0, record=None,
              root: Path | None = None, schema: str = "bbo-1m") -> list[str]:
    """Top-of-book snapshot per minute per contract (Databento bbo-1m). Same money rules as fetch_trades: one
    approval for the total, charged year by year, each raw year saved BEFORE anything else, never bought twice.
    The raw vendor frame is kept whole, so nothing is lost if a column name differs from what build_bbo expects."""
    parent = INSTR["futures"][symbol]["databento"]
    dataset = CFG["futures"]["dataset"]
    d = (root or RAW) / f"{symbol}_{schema}"
    todo = [(a, b) for a, b in year_windows(start, end) if not (d / f"{a}_{b}.parquet").exists()]
    if not todo:
        return [f"{symbol} {schema} {start}->{end}: every year already on disk, nothing to download (no charge)"]
    costs = [sources.databento_cost(parent, a, b, dataset, schema=schema) for a, b in todo]
    total = float(sum(costs))
    if total > max_cost:
        raise RuntimeError(f"Estimated cost ${total:.2f} exceeds --max-cost ${max_cost:.2f}. Nothing downloaded.")
    if not approve(total):
        raise RuntimeError(f"Download not approved (estimate ${total:.2f}). Nothing was downloaded or billed.")
    d.mkdir(parents=True, exist_ok=True)
    out = []
    for (a, b), c in zip(todo, costs):
        df = sources.databento_raw(parent, a, b, dataset, schema)
        df.to_parquet(d / f"{a}_{b}.parquet")                     # saved BEFORE anything can fail
        if record:
            record(c, f"{symbol} {schema} {a}->{b}")
        out.append(f"  {symbol} {schema} {a}->{b}: {len(df):,} rows saved (${c:.2f})")
    return out


BBO_COLS = {"bid_px_00": "bid", "ask_px_00": "ask", "bid_sz_00": "bid_sz", "ask_sz_00": "ask_sz",
            "bid_ct_00": "bid_ct", "ask_ct_00": "ask_ct"}


def build_bbo(symbol: str, price_symbol: str | None = None, root: Path | None = None, schema: str = "bbo-1m") -> list[str]:
    """Front-contract top-of-book per minute -> <symbol>_BBO (bid, ask, sizes, order counts, spread, imbalance). Free.
    Snapshot times are floored to the minute they close (a 09:31:00 snapshot describes the book at the END of the
    09:30 bar, so it is stamped 09:30 like that bar and is usable only from 09:31 - same as the bar's close)."""
    files = sorted(((root or RAW) / f"{symbol}_{schema}").glob("*.parquet"))
    if not files:
        raise FileNotFoundError(f"No raw {schema} for {symbol}")
    front_all = store.read(price_symbol or symbol, "1m")["contract"]
    parts, n_have, n_all = [], 0, 0
    for f in files:                                   # one file at a time: keep only the front contract's rows
        r = pd.read_parquet(f)
        ts = pd.DatetimeIndex(r["ts_recv"] if "ts_recv" in r else r.index).tz_convert("UTC")
        keep = {k: v for k, v in BBO_COLS.items() if k in r}
        x = r[list(keep)].rename(columns=keep)
        x.index = (ts - pd.Timedelta(seconds=1)).floor("1min").rename("ts")   # snapshot at the bar's close
        x["symbol"] = r["symbol"].astype(str).to_numpy()
        x = outrights(x, symbol).reset_index().drop_duplicates(["ts", "symbol"], keep="last").set_index(["ts", "symbol"])
        tsl = x.index.get_level_values("ts")
        front = front_all[(front_all.index >= tsl.min()) & (front_all.index <= tsl.max())]
        key = pd.MultiIndex.from_arrays([front.index, symbol + expiry(front)], names=["ts", "symbol"])
        o = x.reindex(key).droplevel("symbol")
        have = o.notna().all(axis=1) if len(o.columns) else pd.Series(False, index=o.index)
        n_have, n_all = n_have + int(have.sum()), n_all + len(have)
        parts.append(o[have].astype(float))
        del r, x
    out = pd.concat(parts)
    out = out[~out.index.duplicated(keep="last")].sort_index()
    have = pd.Series([n_have / max(n_all, 1)])
    if {"bid_sz", "ask_sz"} <= set(out):
        tot = (out["bid_sz"] + out["ask_sz"]).replace(0, np.nan)
        out["imbalance"] = (out["bid_sz"] - out["ask_sz"]) / tot
    if {"bid", "ask"} <= set(out):
        out["spread"] = out["ask"] - out["bid"]
        # alignment guard (no lookahead): the snapshot stamped t must look like bar t's close, NOT like bar t+1's
        # close. If it matches the NEXT bar better, the timestamps would leak the future - refuse to store.
        full = store.read(price_symbol or symbol, "1m")
        raw_close = full["close"] - (full["adj"] if "adj" in full else 0.0)
        mid = (out["bid"] + out["ask"]) / 2
        e_now = float((mid - raw_close.reindex(out.index)).abs().median())
        e_next = float((mid - raw_close.shift(-1).reindex(out.index)).abs().median())
        if not e_now <= e_next:
            raise DataValidationError(f"{symbol} {schema}: snapshots match the NEXT bar's close better than their own "
                                      f"(median error {e_next:.2f} vs {e_now:.2f} pts) - timestamps would leak the "
                                      f"future; not stored")
    store.write(out, f"{symbol}_BBO", "1m")
    return [f"[OK] {symbol}_BBO: {len(out):,} one-minute book snapshots {out.index.min()} -> {out.index.max()}; "
            f"front-contract coverage {have.mean():.1%} of price bars in range; columns {list(out.columns)}"]

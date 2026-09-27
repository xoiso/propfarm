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

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
CFG = yaml.safe_load((ROOT / "config" / "data.yaml").read_text())
INSTR = yaml.safe_load((ROOT / "config" / "instruments.yaml").read_text())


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
    key = pd.MultiIndex.from_arrays([front.index, front.to_numpy()], names=["ts", "symbol"])
    flow = fb.reindex(key).droplevel("symbol")
    have = flow["n_trades"].notna()
    flow = flow[have].astype(float)
    flow["delta"] = flow["buy_vol"] - flow["sell_vol"]
    store.write(flow, f"{symbol}_FLOW", "1m")
    return [f"[OK] {symbol}_FLOW: {len(flow):,} one-minute flow bars {flow.index.min()} -> {flow.index.max()} "
            f"from {len(files)} month(s); front-contract coverage {have.mean():.1%} of price bars in range"]

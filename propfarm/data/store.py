"""Parquet cache partitioned by symbol/timeframe. Backtests read only from here (no API calls)."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2] / "data" / "parquet"


def _path(symbol: str, timeframe: str, root: Path | None = None) -> Path:
    root = root or ROOT
    safe = symbol.replace("/", "-").replace("^", "")
    return root / f"symbol={safe}" / f"timeframe={timeframe}" / "data.parquet"


def write(df: pd.DataFrame, symbol: str, timeframe: str, root: Path | None = None) -> Path:
    p = _path(symbol, timeframe, root)
    p.parent.mkdir(parents=True, exist_ok=True)
    out = df.copy()
    out.attrs = {}  # roll notes etc. are reported, not persisted
    out.to_parquet(p)
    return p


def read(symbol: str, timeframe: str, start=None, end=None, root: Path | None = None) -> pd.DataFrame:
    p = _path(symbol, timeframe, root)
    if not p.exists():
        raise FileNotFoundError(f"No cached data for {symbol} {timeframe} at {p}. Run: python main.py data fetch")
    df = pd.read_parquet(p)
    return df.loc[start:end] if (start or end) else df


def available(root: Path | None = None) -> list[tuple[str, str]]:
    root = root or ROOT
    return sorted((p.parent.parent.name.split("=", 1)[1], p.parent.name.split("=", 1)[1])
                  for p in root.glob("symbol=*/timeframe=*/data.parquet"))


def write_meta(meta: dict, symbol: str, root: Path | None = None) -> Path:
    """Small JSON sidecar per symbol (e.g. roll timestamps the builder verified exactly)."""
    import json
    p = _path(symbol, "1m", root).parent.parent / "meta.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(meta, indent=1, default=str))
    return p


def read_meta(symbol: str, root: Path | None = None) -> dict:
    import json
    p = _path(symbol, "1m", root).parent.parent / "meta.json"
    return json.loads(p.read_text()) if p.exists() else {}

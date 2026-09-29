"""Free Yahoo inputs for the basis study (results/studies/basis/protocol.md). Run on the owner's PC (the cloud
sandbox cannot reach Yahoo). No keys, no accounts, no money.

    python scripts/fetch_basis_inputs.py     -> data/ext/basis_daily.csv, data/ext/basis_dividends.csv
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import yfinance as yf

OUT = Path(__file__).resolve().parents[1] / "data" / "ext"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    cols = {}
    for tk, name in (("^GSPC", "gspc"), ("^NDX", "ndx"), ("^IRX", "irx"), ("SPY", "spy"), ("QQQ", "qqq")):
        df = yf.download(tk, start="2009-01-01", auto_adjust=False, progress=False, multi_level_index=False)
        if df.empty:
            raise SystemExit(f"Yahoo returned nothing for {tk}")
        cols[name] = df["Close"].astype(float)          # unadjusted close (ETF dividends handled separately)
    daily = pd.DataFrame(cols)
    daily.index = pd.DatetimeIndex(daily.index).tz_localize(None).normalize()
    daily.index.name = "date"
    daily.to_csv(OUT / "basis_daily.csv")
    rows = []
    for tk in ("SPY", "QQQ"):
        d = yf.Ticker(tk).dividends
        for ts, amt in d.items():
            rows.append({"ticker": tk, "date": pd.Timestamp(ts).tz_localize(None).normalize(), "amount": float(amt)})
    pd.DataFrame(rows).to_csv(OUT / "basis_dividends.csv", index=False)
    print(f"basis_daily.csv {len(daily)} rows {daily.index[0].date()}..{daily.index[-1].date()}; "
          f"dividends {len(rows)} rows")


if __name__ == "__main__":
    main()

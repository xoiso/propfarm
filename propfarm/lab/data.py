"""Vault-enforced data access. Research code gets ONLY pre-vault data from here."""
from __future__ import annotations

import json
from datetime import datetime, timezone

import pandas as pd

from ..data import store
from ..engine import vault


def load_research(symbol: str, vault_start: str | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    m1, _ = vault.split_bars(store.read(symbol, "1m"), vault_start)
    d1, _ = vault.split_bars(store.read(symbol, "1d"), vault_start)
    return m1, d1


def read_ext(names) -> dict:
    """External daily signal series (config/data.yaml regime, e.g. SPY/IEF) - ALL rows. Refuses anything that was
    not stored by the Yahoo regime fetch (a same-named equities download would be a different series)."""
    from ..data.pipeline import GEX_SOURCE, REGIME_SOURCE
    out = {}
    for n in names:
        meta = store.read_meta(n)
        if meta.get("source") not in (REGIME_SOURCE, GEX_SOURCE):
            raise ValueError(f"{n}: not a regime/GEX series (meta {meta or 'missing'}) - run: python main.py data "
                             f"fetch --asset {'gex' if n == 'GEX' else 'regime'} --symbols all")
        out[n] = store.read(n, "1d")
    return out


def load_ext(names, vault_start: str | None = None) -> dict:
    """External daily signal series, pre-vault only."""
    return {n: vault.split_bars(df, vault_start)[0] for n, df in read_ext(names).items()}


def check_ext_coverage(ext: dict, m1: pd.DataFrame, max_gap_days: int = 7) -> None:
    """External series must reach the last futures day (else every later session would reuse a stale close)."""
    from ..data.sessions import trading_day
    if not ext or not len(m1):
        return
    last = pd.Timestamp(trading_day(m1.index[-1:])[0])
    for n, df in ext.items():
        d = df.index.tz_localize(None) if df.index.tz is not None else df.index
        if not len(d) or (last - d.max()).days > max_gap_days:
            raise ValueError(f"{n} ends {d.max() if len(d) else 'empty'}, futures data runs to {last.date()}: "
                             f"re-fetch it (python main.py data fetch --asset regime --symbols all)")


def log_attempt(who: str, reason: str, allowed: bool) -> None:
    entries = vault.log()
    entries.append({"attempt_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "who": who,
                    "reason": reason, "allowed": allowed})
    vault.LOG.parent.mkdir(exist_ok=True)
    vault.LOG.write_text(json.dumps(entries, indent=2, default=str))

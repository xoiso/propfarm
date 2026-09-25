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


def log_attempt(who: str, reason: str, allowed: bool) -> None:
    entries = vault.log()
    entries.append({"attempt_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "who": who,
                    "reason": reason, "allowed": allowed})
    vault.LOG.parent.mkdir(exist_ok=True)
    vault.LOG.write_text(json.dumps(entries, indent=2, default=str))

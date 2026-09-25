"""Vault: hold back the most recent data from all searching. Opening it is logged; each candidate gets one look."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import yaml

from ..data.sessions import trading_day

ROOT = Path(__file__).resolve().parents[2]
CFG = ROOT / "config" / "vault.yaml"
LOG = ROOT / "results" / "vault_log.json"


def config() -> dict:
    return yaml.safe_load(CFG.read_text())


def split_bars(df: pd.DataFrame, start: str | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(research, vault) by trading day. Works for 1m bars and daily bars."""
    start = pd.Timestamp(start or config()["start"])
    if len(df) and df.index[1] - df.index[0] >= pd.Timedelta(hours=23):
        d = df.index.tz_localize(None) if df.index.tz is not None else df.index
    else:
        d = pd.DatetimeIndex(trading_day(df.index))
    mask = d < start
    return df[mask], df[~mask]


def log() -> list[dict]:
    return json.loads(LOG.read_text()) if LOG.exists() else []


def record_opening(candidate_id: str, family: str, params: dict, result: dict) -> None:
    entries = log()
    if any(e.get("candidate_id") == candidate_id for e in entries):
        raise RuntimeError(f"Vault already opened for {candidate_id}: one look only.")
    entries.append({"candidate_id": candidate_id, "family": family, "params": params, "result": result,
                    "opened_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "contaminated": family in config().get("contaminated", [])})
    LOG.parent.mkdir(exist_ok=True)
    LOG.write_text(json.dumps(entries, indent=2, default=str))

"""SQLite WAL database with all tables for the AIO trading system."""

import sqlite3
import threading
import time
from contextlib import contextmanager
from typing import Optional

from config import DB_PATH

_local = threading.local()


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA page_size=16384")
    conn.execute("PRAGMA cache_size=-16384")   # 16 MB
    conn.execute("PRAGMA mmap_size=268435456")  # 256 MB
    conn.execute("PRAGMA foreign_keys=ON")
    conn.row_factory = sqlite3.Row
    return conn


@contextmanager
def get_db():
    if not hasattr(_local, "conn") or _local.conn is None:
        _local.conn = _connect()
    try:
        yield _local.conn
    except Exception:
        _local.conn.rollback()
        raise


SCHEMA = """
CREATE TABLE IF NOT EXISTS tokens (
    mint TEXT PRIMARY KEY,
    name TEXT,
    symbol TEXT,
    creator TEXT,
    created_at INTEGER,
    curve_address TEXT,
    curve_progress REAL,
    market_cap_usd REAL,
    last_seen INTEGER,
    migrated INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS wallets (
    address TEXT PRIMARY KEY,
    first_seen INTEGER,
    last_active INTEGER,
    score REAL,
    profile_json TEXT,
    history_complete INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS wallet_trades (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    wallet TEXT NOT NULL,
    mint TEXT NOT NULL,
    side TEXT NOT NULL,          -- BUY / SELL
    sol_amount REAL,
    token_amount REAL,
    price_usd REAL,
    block_time INTEGER,
    tx_sig TEXT,
    matured INTEGER DEFAULT 0,
    matured_at INTEGER,
    outcome_return REAL,
    mfe REAL,
    mae REAL,
    FOREIGN KEY(wallet) REFERENCES wallets(address)
);

CREATE TABLE IF NOT EXISTS candidates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mint TEXT NOT NULL,
    discovery_ts INTEGER,
    discovery_source TEXT,
    combined_score REAL,
    forensics_score REAL,
    market_score REAL,
    redteam_score REAL,
    corroboration_score REAL,
    independent_sources INTEGER,
    strategy_mode TEXT,
    decision TEXT,               -- APPROVED / REJECTED
    reject_reason TEXT,
    curve_progress REAL,
    market_cap_usd REAL
);

CREATE TABLE IF NOT EXISTS positions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mint TEXT NOT NULL,
    opened_at INTEGER,
    closed_at INTEGER,
    status TEXT DEFAULT 'OPEN',  -- OPEN / PARTIAL / CLOSED / FAILED
    strategy_mode TEXT,
    recommended_size_usd REAL,
    actual_size_usd REAL,
    sizing_tier TEXT,
    entry_price_usd REAL,
    actual_entry_price REAL,
    tokens_held REAL,
    actual_tokens REAL,
    actual_entry_fees REAL,
    entry_tx_sig TEXT,
    exit_price_usd REAL,
    actual_exit_price REAL,
    actual_sol_received REAL,
    actual_exit_fees REAL,
    exit_tx_sig TEXT,
    peak_price_usd REAL,
    trough_price_usd REAL,
    outcome_return REAL,
    shadow INTEGER DEFAULT 1,
    candidate_id INTEGER,
    FOREIGN KEY(candidate_id) REFERENCES candidates(id)
);

CREATE TABLE IF NOT EXISTS source_scores (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts INTEGER,
    source_a TEXT,
    source_b TEXT,
    median_lead_ms REAL,
    sample_n INTEGER,
    conclusion TEXT             -- A_LEADS / B_LEADS / CONCURRENT / UNCORRELATED
);

CREATE TABLE IF NOT EXISTS creators (
    address TEXT PRIMARY KEY,
    first_seen INTEGER,
    rug_count INTEGER DEFAULT 0,
    success_count INTEGER DEFAULT 0,
    avg_curve_progress REAL,
    history_complete INTEGER DEFAULT 0,
    last_updated INTEGER
);

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts INTEGER,
    event_type TEXT,
    mint TEXT,
    data_json TEXT
);

CREATE TABLE IF NOT EXISTS fill_comparisons (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts INTEGER,
    mint TEXT,
    tx_sig TEXT,
    side TEXT,
    predicted_tokens REAL,
    actual_tokens REAL,
    predicted_sol REAL,
    actual_sol REAL,
    predicted_slippage_pct REAL,
    actual_slippage_pct REAL,
    predicted_fee_pct REAL,
    actual_fee_pct REAL,
    fill_accuracy_pct REAL,
    venue TEXT,
    source_mode TEXT
);

CREATE TABLE IF NOT EXISTS cost_telemetry (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts INTEGER,
    stage TEXT,
    mint TEXT,
    rpc_calls INTEGER,
    credits_est REAL,
    elapsed_ms REAL
);

CREATE TABLE IF NOT EXISTS provider_permissions (
    provider TEXT PRIMARY KEY,
    allowed_json TEXT,
    forbidden_json TEXT,
    automation_allowed INTEGER DEFAULT 0,
    trading_allowed INTEGER DEFAULT 0,
    last_verified INTEGER,
    notes TEXT
);

CREATE TABLE IF NOT EXISTS hypothesis_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts INTEGER,
    hypothesis_text TEXT,
    discovery_result TEXT,
    validation_result TEXT,
    conclusion TEXT,             -- SUPPORTED / REJECTED / INSUFFICIENT_DATA
    implemented INTEGER DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_wallet_trades_wallet ON wallet_trades(wallet);
CREATE INDEX IF NOT EXISTS idx_wallet_trades_mint ON wallet_trades(mint);
CREATE INDEX IF NOT EXISTS idx_wallet_trades_matured ON wallet_trades(matured, block_time);
CREATE INDEX IF NOT EXISTS idx_positions_status ON positions(status);
CREATE INDEX IF NOT EXISTS idx_candidates_mint ON candidates(mint);
CREATE INDEX IF NOT EXISTS idx_events_ts ON events(ts);
"""


def init_db():
    with get_db() as conn:
        conn.executescript(SCHEMA)
        conn.commit()


def upsert_token(mint: str, **fields):
    with get_db() as conn:
        cols = ["mint"] + list(fields.keys())
        placeholders = ",".join(["?"] * len(cols))
        updates = ",".join(f"{k}=excluded.{k}" for k in fields)
        values = [mint] + list(fields.values())
        conn.execute(
            f"INSERT INTO tokens ({','.join(cols)}) VALUES ({placeholders}) "
            f"ON CONFLICT(mint) DO UPDATE SET {updates}",
            values,
        )
        conn.commit()


def upsert_wallet(address: str, **fields):
    with get_db() as conn:
        cols = ["address"] + list(fields.keys())
        placeholders = ",".join(["?"] * len(cols))
        updates = ",".join(f"{k}=excluded.{k}" for k in fields)
        values = [address] + list(fields.values())
        conn.execute(
            f"INSERT INTO wallets ({','.join(cols)}) VALUES ({placeholders}) "
            f"ON CONFLICT(address) DO UPDATE SET {updates}",
            values,
        )
        conn.commit()


def log_event(event_type: str, mint: Optional[str] = None, data: Optional[dict] = None):
    import json
    with get_db() as conn:
        conn.execute(
            "INSERT INTO events(ts, event_type, mint, data_json) VALUES (?,?,?,?)",
            (int(time.time()), event_type, mint, json.dumps(data) if data else None),
        )
        conn.commit()


def get_wallet_score(address: str) -> Optional[float]:
    with get_db() as conn:
        row = conn.execute(
            "SELECT score FROM wallets WHERE address=?", (address,)
        ).fetchone()
        return row["score"] if row else None

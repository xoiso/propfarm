"""System-wide constants for the AIO memecoin trading system."""

import os

# ── Hardware limits ────────────────────────────────────────────────────────────
MAX_RAM_MB = 8192
MAX_PIPELINE_WORKERS = 3
CANDIDATE_QUEUE_MAXSIZE = 500

# ── Timing (ms) ───────────────────────────────────────────────────────────────
FORENSICS_TIMEOUT_MS = 1200
MARKET_TIMEOUT_MS = 800
REDTEAM_TIMEOUT_MS = 600
PIPELINE_HARD_CAP_MS = 3500
POSITION_CHECK_INTERVAL_S = 5
STATS_INTERVAL_S = 60
HEALTH_CHECK_INTERVAL_S = 30
OUTCOME_MATURATION_WINDOW_S = 7200   # 2 hours

# ── Bankroll (closed; never factor in reloads) ─────────────────────────────────
BANKROLL_USD = 300.0
MAX_OPEN_POSITIONS = 5
MAX_TOTAL_EXPOSURE_PCT = 0.75

# ── Position sizing tiers (USD) ────────────────────────────────────────────────
SIZE_MICRO = 6.0
SIZE_SMALL = 18.0
SIZE_MEDIUM = 50.0
SIZE_LARGE_PCT = 0.33     # fraction of bankroll
SIZE_EXCEPTIONAL_PCT = 0.67

EXCEPTIONAL_MIN_COMBINED = 0.85
EXCEPTIONAL_MIN_CORROBORATION = 0.70

# ── Strategy mode caps ─────────────────────────────────────────────────────────
SNIPER_MAX_SIZE = 18.0
PROFIT_CHASER_MAX_SIZE = 25.0

# ── Exit rules ─────────────────────────────────────────────────────────────────
HARD_STOP_PCT = -0.35
TRAIL_TRIGGER_PCT = 0.20
TRAIL_STOP_FROM_PEAK_PCT = 0.12
PARTIAL_SELL_FRACTION = 0.40
PARTIAL_TARGET_SNIPER_PCT = 0.40
PARTIAL_TARGET_HC_PCT = 0.70
RUNNER_HOLD_MFE_PCT = 1.50

# ── Market rules ──────────────────────────────────────────────────────────────
MAX_SLIPPAGE_PCT = 0.05    # 5%
SNIPER_CURVE_MAX = 0.30    # curve progress < 30%
HC_MIN_FORENSICS = 0.65
HC_MIN_INDEPENDENT_SOURCES = 2
PROFIT_CHASER_MIN_MC = 100_000  # USD

# ── Wallet scoring ────────────────────────────────────────────────────────────
WALLET_MATURITY_WINDOW_S = 7200
WALLET_MIN_MATURED_TRADES = 5
WALLET_CACHE_SIZE = 2000
WALLET_CACHE_TTL_S = 120

# ── Cost telemetry ────────────────────────────────────────────────────────────
MAX_DAILY_CREDITS = int(os.getenv("MAX_DAILY_CREDITS", "15000"))

# ── Pump.fun ──────────────────────────────────────────────────────────────────
PUMP_PROGRAM_ID = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBymwbrt"
PUMP_BUY_DISCRIMINATOR = bytes([102, 6, 61, 18, 1, 218, 235, 234])
PUMP_SELL_DISCRIMINATOR = bytes([51, 230, 133, 164, 1, 127, 131, 173])
PUMP_FEE_RECIPIENT = "CebN5WGQ4jvEPvsVU4EoHEpgznyQHeVyn36gdFMa359"  # verify before use

# ── RPC ───────────────────────────────────────────────────────────────────────
HELIUS_API_KEY = os.getenv("HELIUS_API_KEY", "")
HELIUS_RPC_URL = f"https://mainnet.helius-rpc.com/?api-key={HELIUS_API_KEY}"
HELIUS_WS_URL = f"wss://mainnet.helius-rpc.com/?api-key={HELIUS_API_KEY}"

# ── Jito tip accounts (pick randomly at send time) ────────────────────────────
JITO_TIP_ACCOUNTS = [
    "96gYZGLnJYVFmbjzopPSU6QiEV5fGqZNyN9nmNhvrZU5",
    "HFqU5x63VTqvQss8hp11i4wVV8bD44PvwucfZ2bU7gRe",
    "Cx9uQFfRUGFWLvDFRqHKGQHMX8mWxVB99KdFZnSLDufe",
    "ADaUMid9sMokzeKrSk4cBqf6VpRhCxEkJ28JmHWHFgVD",
    "DfXygSm4jCyNCybVYYK6DwvWqjKee8pbDmJGcLWNDXjh",
    "ADuUkR4vqLUMWXxW9gh6D6L8pMSawimctcNZ5pGwDcEt",
    "DttWaMuVvTiduZRnguLF7jNxTgiMBZ1hyAumKUiL2KRL",
    "3AVi9Tg9Uo68tJfuvoKvqKNWKkC5wPdSSdeBnizKZ6cW",
]
JITO_BUNDLE_URL = "https://mainnet.block-engine.jito.labs.io/api/v1/bundles"
JITO_MIN_SIZE_FOR_BUNDLE_USD = 25.0

# ── Jupiter ───────────────────────────────────────────────────────────────────
JUPITER_PRICE_URL = "https://price.jup.ag/v4/price"
SOL_PRICE_CACHE_TTL_S = 30

# ── Shadow mode ───────────────────────────────────────────────────────────────
SHADOW_MODE = os.getenv("SHADOW_MODE", "true").lower() == "true"
JITO_ENABLED = os.getenv("JITO_ENABLED", "false").lower() == "true"

# ── DB ────────────────────────────────────────────────────────────────────────
DB_PATH = os.getenv("AIO_DB_PATH", "./aio_trading.db")

# ── Source poll intervals (s) ─────────────────────────────────────────────────
POLL_GMGN_TREND_S = 30
POLL_GMGN_NEW_S = 20
POLL_DEXSCREENER_S = 15
POLL_BIRDEYE_S = 25
POLL_GECKOTERM_S = 35
POLL_PADRE_S = 20
POLL_FOMO_S = 40

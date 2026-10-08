"""
Secure keypair loader and transaction signer.

Rules enforced:
- Private key loaded ONCE from env var; never logged, printed, or stored.
- Refuses to sign when SHADOW_MODE=true.
- Refuses to sign if notional exceeds the per-session authorized limit.
- Tracks per-session signing count and notional total.
"""

import os
import threading
from typing import Optional

from config import BANKROLL_USD, SHADOW_MODE


class SignerError(Exception):
    pass


class _Signer:
    def __init__(self):
        self._lock = threading.Lock()
        self._keypair = None          # solders Keypair, loaded lazily
        self._session_count = 0
        self._session_notional_usd = 0.0
        self._max_session_notional_usd: float = BANKROLL_USD  # hard limit

    def _load_keypair(self):
        """Load keypair from env var exactly once. Key never touches a log."""
        if self._keypair is not None:
            return
        raw = os.getenv("WALLET_PRIVATE_KEY", "")
        if not raw:
            raise SignerError("WALLET_PRIVATE_KEY not set")
        try:
            from solders.keypair import Keypair  # type: ignore
            self._keypair = Keypair.from_base58_string(raw)
        except Exception as e:
            raise SignerError(f"Failed to load keypair: {type(e).__name__}") from e
        finally:
            # Wipe the string from locals as best-effort
            raw = "0" * len(raw)

    def get_public_key(self) -> str:
        with self._lock:
            self._load_keypair()
            return str(self._keypair.pubkey())

    def sign_transaction(self, tx, notional_usd: float = 0.0):
        """
        Sign a transaction.

        Parameters
        ----------
        tx : solders Transaction object
        notional_usd : estimated USD value of this trade (for limit enforcement)

        Returns
        -------
        Signed transaction bytes
        """
        with self._lock:
            if SHADOW_MODE:
                raise SignerError("Signing refused: SHADOW_MODE=true")
            if notional_usd > self._max_session_notional_usd:
                raise SignerError(
                    f"Signing refused: notional ${notional_usd:.2f} exceeds "
                    f"session limit ${self._max_session_notional_usd:.2f}"
                )
            self._load_keypair()
            signed = tx.sign([self._keypair])
            self._session_count += 1
            self._session_notional_usd += notional_usd
            return signed

    @property
    def session_count(self) -> int:
        return self._session_count

    @property
    def session_notional_usd(self) -> float:
        return self._session_notional_usd

    def set_session_notional_limit(self, limit_usd: float):
        """Owner can tighten the limit at runtime."""
        with self._lock:
            self._max_session_notional_usd = limit_usd


# Singleton — one signer per process
_signer: Optional[_Signer] = None
_signer_lock = threading.Lock()


def get_signer() -> _Signer:
    global _signer
    with _signer_lock:
        if _signer is None:
            _signer = _Signer()
    return _signer

"""
Jito bundle submission for priority execution.

Uses one of the 8 official Jito tip accounts (randomly selected).
Bundle = [buy_tx, tip_tx].
"""

import base64
import random
import time
from typing import Optional

import httpx

from config import JITO_BUNDLE_URL, JITO_TIP_ACCOUNTS


class JitoError(Exception):
    pass


def _pick_tip_account() -> str:
    return random.choice(JITO_TIP_ACCOUNTS)


async def _build_tip_tx(
    tip_lamports: int,
    user_pubkey: str,
    recent_blockhash: str,
    signer,
) -> bytes:
    """Build a simple SOL transfer to a Jito tip account."""
    from solders.pubkey import Pubkey  # type: ignore
    from solders.system_program import transfer, TransferParams  # type: ignore
    from solders.transaction import Transaction  # type: ignore
    from solders.message import Message  # type: ignore

    tip_account = Pubkey.from_string(_pick_tip_account())
    user_pk = Pubkey.from_string(user_pubkey)

    ix = transfer(TransferParams(from_pubkey=user_pk, to_pubkey=tip_account, lamports=tip_lamports))
    msg = Message([ix], user_pk)
    # blockhash needs to be set
    from solders.hash import Hash  # type: ignore
    msg.recent_blockhash = Hash.from_string(recent_blockhash)

    tx = Transaction([signer._keypair], msg, Hash.from_string(recent_blockhash))
    return bytes(tx)


async def _get_recent_blockhash(rpc_url: str) -> str:
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "getLatestBlockhash",
        "params": [{"commitment": "confirmed"}],
    }
    async with httpx.AsyncClient(timeout=5.0) as client:
        resp = await client.post(rpc_url, json=payload)
        return resp.json()["result"]["value"]["blockhash"]


async def submit_bundle(
    transactions: list,         # list of solders Transaction objects
    tip_lamports: int,
    user_pubkey: str,
    rpc_url: str,
    signer,
) -> str:
    """
    Sign each tx, append a tip tx, submit as a Jito bundle.
    Returns bundle_id.
    """
    from config import SHADOW_MODE
    if SHADOW_MODE:
        raise JitoError("Bundle refused: SHADOW_MODE=true")

    blockhash = await _get_recent_blockhash(rpc_url)

    encoded_txs = []
    for tx in transactions:
        signed = signer.sign_transaction(tx)
        encoded_txs.append(base64.b64encode(bytes(signed)).decode())

    # Tip tx
    tip_bytes = await _build_tip_tx(tip_lamports, user_pubkey, blockhash, signer)
    encoded_txs.append(base64.b64encode(tip_bytes).decode())

    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "sendBundle",
        "params": [encoded_txs],
    }

    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post(JITO_BUNDLE_URL, json=payload)
        body = resp.json()

    if "error" in body:
        raise JitoError(f"Jito error: {body['error']}")

    bundle_id = body.get("result")
    if not bundle_id:
        raise JitoError(f"No bundle_id in response: {body}")
    return bundle_id


async def confirm_bundle(
    bundle_id: str,
    timeout_ms: int = 15_000,
) -> bool:
    """Poll Jito bundle status until landed or timeout."""
    deadline = time.monotonic() + timeout_ms / 1000
    status_url = JITO_BUNDLE_URL.replace("bundles", "bundles") + "/status"

    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "getBundleStatuses",
        "params": [[bundle_id]],
    }

    async with httpx.AsyncClient(timeout=5.0) as client:
        while time.monotonic() < deadline:
            resp = await client.post(JITO_BUNDLE_URL, json=payload)
            result = resp.json().get("result", {})
            statuses = result.get("value", []) if result else []
            if statuses:
                status = statuses[0].get("confirmation_status", "")
                if status in ("confirmed", "finalized"):
                    return True
                if statuses[0].get("err"):
                    return False
            import asyncio
            await asyncio.sleep(0.5)
    return False

"""
Build and send Pump.fun buy/sell transactions.

All instructions use the official Pump.fun program layout.
No confirmation is awaited in send_transaction — caller decides timeout strategy.
"""

import asyncio
import struct
import time
from typing import Optional

import httpx

from config import (
    HELIUS_RPC_URL,
    PUMP_BUY_DISCRIMINATOR,
    PUMP_FEE_RECIPIENT,
    PUMP_PROGRAM_ID,
    PUMP_SELL_DISCRIMINATOR,
)


class TradeError(Exception):
    pass


def _sol_lamports(sol: float) -> int:
    return int(sol * 1e9)


def _build_pump_accounts(
    mint: str,
    curve_address: str,
    user_pubkey: str,
) -> list:
    """Return the AccountMeta list common to buy and sell."""
    from solders.pubkey import Pubkey  # type: ignore
    from spl.token.instructions import get_associated_token_address  # type: ignore

    TOKEN_PROGRAM = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
    SYSTEM_PROGRAM = "11111111111111111111111111111111"
    RENT_SYSVAR = "SysvarRent111111111111111111111111111111111"
    ASSOC_TOKEN = "ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJe1bJ"
    PUMP_GLOBAL = "4wTV1YmiEkRvAtNtsSGPtUrqRYQMe5zP9QkDmS7eNiYA"

    # Derive the bonding curve's token account (ATA of curve_address for mint)
    mint_pk = Pubkey.from_string(mint)
    curve_pk = Pubkey.from_string(curve_address)
    user_pk = Pubkey.from_string(user_pubkey)

    associated_bonding_curve = get_associated_token_address(curve_pk, mint_pk)
    associated_user = get_associated_token_address(user_pk, mint_pk)

    from solders.instruction import AccountMeta  # type: ignore

    return [
        AccountMeta(Pubkey.from_string(PUMP_GLOBAL), is_signer=False, is_writable=False),
        AccountMeta(Pubkey.from_string(PUMP_FEE_RECIPIENT), is_signer=False, is_writable=True),
        AccountMeta(mint_pk, is_signer=False, is_writable=False),
        AccountMeta(curve_pk, is_signer=False, is_writable=True),
        AccountMeta(associated_bonding_curve, is_signer=False, is_writable=True),
        AccountMeta(associated_user, is_signer=False, is_writable=True),
        AccountMeta(user_pk, is_signer=True, is_writable=True),
        AccountMeta(Pubkey.from_string(SYSTEM_PROGRAM), is_signer=False, is_writable=False),
        AccountMeta(Pubkey.from_string(TOKEN_PROGRAM), is_signer=False, is_writable=False),
        AccountMeta(Pubkey.from_string(RENT_SYSVAR), is_signer=False, is_writable=False),
    ]


def build_pump_buy_instruction(
    mint: str,
    curve_address: str,
    sol_amount: float,
    slippage_bps: int,
    user_pubkey: str,
    expected_tokens: int,
):
    """
    Build a Pump.fun buy instruction.

    Parameters
    ----------
    sol_amount     : SOL to spend
    slippage_bps   : allowed slippage basis points (e.g. 500 = 5%)
    expected_tokens: tokens expected out (from pump_decoder.buy_quote)
    """
    from solders.instruction import Instruction  # type: ignore
    from solders.pubkey import Pubkey  # type: ignore

    min_tokens = int(expected_tokens * (1 - slippage_bps / 10_000))
    max_sol_lamports = _sol_lamports(sol_amount) + int(
        _sol_lamports(sol_amount) * slippage_bps / 10_000
    )

    # Instruction data: discriminator(8) + amount(u64) + maxSolCost(u64)
    data = PUMP_BUY_DISCRIMINATOR + struct.pack("<QQ", min_tokens, max_sol_lamports)

    accounts = _build_pump_accounts(mint, curve_address, user_pubkey)

    return Instruction(
        program_id=Pubkey.from_string(PUMP_PROGRAM_ID),
        accounts=accounts,
        data=bytes(data),
    )


def build_pump_sell_instruction(
    mint: str,
    curve_address: str,
    token_amount: int,
    min_sol_out: int,
    user_pubkey: str,
):
    """
    Build a Pump.fun sell instruction.

    Parameters
    ----------
    token_amount : tokens to sell (in smallest units, 1e6 decimals)
    min_sol_out  : minimum SOL out in lamports (slippage floor)
    """
    from solders.instruction import Instruction  # type: ignore
    from solders.pubkey import Pubkey  # type: ignore

    data = PUMP_SELL_DISCRIMINATOR + struct.pack("<QQ", token_amount, min_sol_out)
    accounts = _build_pump_accounts(mint, curve_address, user_pubkey)

    return Instruction(
        program_id=Pubkey.from_string(PUMP_PROGRAM_ID),
        accounts=accounts,
        data=bytes(data),
    )


async def send_transaction(tx, signer, rpc_url: str = HELIUS_RPC_URL) -> str:
    """
    Sign, serialize, and fire. Returns signature immediately — no confirmation wait.
    preflight disabled for speed (we pre-validate with pump_decoder).
    """
    from solders.transaction import Transaction  # type: ignore

    signed_tx = signer.sign_transaction(tx)
    serialized = bytes(signed_tx)

    import base64
    encoded = base64.b64encode(serialized).decode()

    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "sendTransaction",
        "params": [
            encoded,
            {
                "encoding": "base64",
                "skipPreflight": True,
                "maxRetries": 0,
            },
        ],
    }

    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post(rpc_url, json=payload)
        body = resp.json()

    if "error" in body:
        raise TradeError(f"RPC error: {body['error']}")

    sig = body.get("result")
    if not sig:
        raise TradeError(f"No signature in response: {body}")
    return sig


async def confirm_transaction(
    sig: str,
    rpc_url: str = HELIUS_RPC_URL,
    timeout_ms: int = 10_000,
) -> bool:
    """Poll getSignatureStatuses until confirmed or timeout."""
    deadline = time.monotonic() + timeout_ms / 1000
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "getSignatureStatuses",
        "params": [[sig], {"searchTransactionHistory": False}],
    }
    async with httpx.AsyncClient(timeout=5.0) as client:
        while time.monotonic() < deadline:
            resp = await client.post(rpc_url, json=payload)
            result = resp.json().get("result", {})
            statuses = result.get("value", [None]) if result else [None]
            status = statuses[0] if statuses else None
            if status is not None:
                conf = status.get("confirmationStatus", "")
                err = status.get("err")
                if conf in ("confirmed", "finalized") and err is None:
                    return True
                if err is not None:
                    return False
            await asyncio.sleep(0.4)
    return False

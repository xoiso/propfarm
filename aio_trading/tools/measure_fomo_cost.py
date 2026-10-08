"""
CLI tool: measure FOMO's real on-chain execution cost.

Usage:
  python measure_fomo_cost.py <tx_sig> <mint>

Decodes the real on-chain tx and reports: route, fomo_fee_pct, effective_cost_pct.
Saves result to DB events table.
"""

import asyncio
import sys
import os

# Allow running from the aio_trading directory
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


async def main(tx_sig: str, mint: str):
    from db import init_db, log_event
    from adapters.fomo import probe_fomo_tx, record_fomo_fee

    init_db()

    print(f"[FOMO PROBE] Fetching tx {tx_sig[:16]}... for mint {mint[:16]}...")

    result = await probe_fomo_tx(tx_sig, mint)

    if result is None:
        print("[FOMO PROBE] Failed to decode transaction")
        return

    print(f"\n{'='*50}")
    print(f"Route:              {result.route}")
    print(f"SOL gross spent:    {result.sol_gross:.6f} SOL")
    print(f"SOL to curve:       {result.sol_to_curve:.6f} SOL")
    print(f"FOMO fee:           {result.fomo_fee_sol:.6f} SOL ({result.fomo_fee_pct:.2%})")
    print(f"Effective cost:     {result.effective_cost_pct:.2%} above curve price")
    print(f"{'='*50}")

    record_fomo_fee(result.fomo_fee_pct)

    log_event(
        "FOMO_PROBE",
        mint=mint,
        data={
            "tx_sig": tx_sig,
            "route": result.route,
            "sol_gross": result.sol_gross,
            "sol_to_curve": result.sol_to_curve,
            "fomo_fee_sol": result.fomo_fee_sol,
            "fomo_fee_pct": result.fomo_fee_pct,
            "effective_cost_pct": result.effective_cost_pct,
        },
    )
    print("[FOMO PROBE] Result saved to DB.")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python measure_fomo_cost.py <tx_sig> <mint>")
        sys.exit(1)
    asyncio.run(main(sys.argv[1], sys.argv[2]))

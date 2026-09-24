"""Local Databento spend ledger.

Databento's API has no balance endpoint, so remaining credit is tracked here: a starting credit
(default $125 sign-up credit; correct it anytime from databento.com -> Billing with
`python main.py data credit --set <amount>`) minus every download approved through this project.
Downloads made outside this project are invisible to the ledger - the Billing page is the truth.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

LEDGER = Path(__file__).resolve().parent.parent / "data" / "billing" / "ledger.csv"
DEFAULT_CREDIT = 125.0


def _rows(path: Path | None = None) -> list[dict]:
    path = path or LEDGER
    if not path.exists():
        return []
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def _append(kind: str, amount: float, note: str, path: Path | None = None) -> None:
    path = path or LEDGER
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    with path.open("a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["time_utc", "kind", "amount", "note"])
        w.writerow([datetime.now(timezone.utc).isoformat(timespec="seconds"), kind, f"{amount:.2f}", note])


def remaining_credit(path: Path | None = None) -> float:
    """Latest 'set' balance (or the sign-up default) minus spends recorded after it."""
    bal = DEFAULT_CREDIT
    for r in _rows(path):
        if r["kind"] == "set":
            bal = float(r["amount"])
        elif r["kind"] == "spend":
            bal -= float(r["amount"])
    return max(bal, 0.0)


def set_credit(amount: float, path: Path | None = None) -> None:
    _append("set", amount, "owner-entered balance from Databento Billing page", path)


def record_spend(amount: float, note: str, path: Path | None = None) -> None:
    _append("spend", amount, note, path)


@dataclass(frozen=True)
class Split:
    cost: float
    credit_before: float
    from_credit: float
    from_card: float

    @property
    def credit_after(self) -> float:
        return self.credit_before - self.from_credit

    @property
    def source(self) -> str:
        if self.from_card <= 0:
            return "CREDIT ONLY - your card is NOT charged"
        if self.from_credit <= 0:
            return "YOUR BANK CARD - no credit left"
        return "CREDIT + YOUR BANK CARD - credit runs out on this download"


def split(cost: float, path: Path | None = None) -> Split:
    credit = remaining_credit(path)
    use = min(cost, credit)
    return Split(cost, credit, use, round(cost - use, 2))

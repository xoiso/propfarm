"""Append-only research ledger. Every evaluated variant is a trial - failures, reruns and ablations included -
and every family-level verdict is recorded. Nothing is ever deleted or edited."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "results" / "ledger"
TRIALS = "trials.jsonl"
VERDICTS = "verdicts.jsonl"


def _path(name: str, root: Path | None = None) -> Path:
    r = root or ROOT
    r.mkdir(parents=True, exist_ok=True)
    return r / name


def append(name: str, records: list[dict], root: Path | None = None) -> None:
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with _path(name, root).open("a") as f:
        for r in records:
            f.write(json.dumps({"ts": now, **r}, default=str) + "\n")


def read(name: str, root: Path | None = None) -> list[dict]:
    p = _path(name, root)
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []


def totals(root: Path | None = None) -> dict:
    t = read(TRIALS, root)
    v = read(VERDICTS, root)
    by_fam: dict[str, int] = {}
    for r in t:
        by_fam[r.get("family", "?")] = by_fam.get(r.get("family", "?"), 0) + 1
    return {"trials_total": len(t), "trials_by_family": by_fam, "family_evaluations": len(v),
            "verdicts": {k: sum(1 for x in v if x.get("verdict") == k) for k in ("PASS", "FAIL", "INCONCLUSIVE")}}


LEGACY = [  # searches run before the ledger existed; they count too (and they looked at vault data)
    {"family": "sweep_reclaim@v0", "stage": "legacy", "n_variants": 48, "note": "2026-09-24 single-split study on 2025-09..2026-08 (now vault)"},
    {"family": "iv_walls@v0", "stage": "legacy", "n_variants": 72, "note": "2026-09-25 single-split study on 2025-09..2026-08 (now vault)"},
]


def ensure_legacy(root: Path | None = None) -> None:
    t = read(TRIALS, root)
    if any(r.get("stage") == "legacy" for r in t):
        return
    recs = []
    for L in LEGACY:
        recs += [{"family": L["family"], "stage": "legacy", "variant": i, "note": L["note"]} for i in range(L["n_variants"])]
    append(TRIALS, recs, root)
    append(VERDICTS, [{"family": "sweep_reclaim@v0", "verdict": "FAIL", "stage": "legacy",
                       "reasons": ["OOS PF 0.58, PBO 0.84, below random baseline"]},
                      {"family": "iv_walls@v0", "verdict": "INCONCLUSIVE", "stage": "legacy",
                       "reasons": ["only 2 OOS trades; DSR 0.07 after 72 trials"]}], root)

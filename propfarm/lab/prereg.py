"""Preregistration: freeze a family's hypothesis, grid, ablations, kill criteria and walk-forward design BEFORE
its first result exists. Later runs must match the frozen record exactly, or they refuse to run."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import yaml

from .provenance import sha, text_bytes
from .registry import Family

ROOT = Path(__file__).resolve().parents[2]
PREREG = ROOT / "results" / "prereg"
KILL = ROOT / "config" / "kill_criteria.yaml"
RESEARCH = ROOT / "config" / "research.yaml"


class FrozenSpecError(RuntimeError):
    pass


def current(fam: Family, kill_path: Path = KILL, research_path: Path = RESEARCH) -> dict:
    return {"family": fam.key, "spec_hash": fam.spec_hash(), "hypothesis": fam.hypothesis, "grid": fam.grid,
            "ablations": fam.ablations, "kill_criteria": yaml.safe_load(kill_path.read_text()),
            "kill_criteria_hash": sha(text_bytes(kill_path))[:16],
            "research_config": yaml.safe_load(research_path.read_text()),
            "research_config_hash": sha(text_bytes(research_path))[:16]}


def ensure(fam: Family, root: Path = PREREG, kill_path: Path = KILL, research_path: Path = RESEARCH) -> dict:
    """Register on first use; afterwards verify nothing changed."""
    root.mkdir(parents=True, exist_ok=True)
    p = root / f"{fam.key}.json"
    cur = current(fam, kill_path, research_path)
    if not p.exists():
        rec = {**cur, "registered_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        p.write_text(json.dumps(rec, indent=2, default=str))
        return rec
    rec = json.loads(p.read_text())
    for k in ("spec_hash", "kill_criteria_hash", "research_config_hash"):
        if rec[k] != cur[k]:
            raise FrozenSpecError(
                f"{fam.key}: {k} changed since preregistration ({rec[k]} -> {cur[k]}). Kill criteria, walk-forward "
                f"design and strategy spec are frozen once registered. Bump the family version to test the change "
                f"(it will be logged as new trials).")
    return rec

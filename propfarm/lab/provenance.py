"""Reproducibility fingerprints: code, configs, data, environment."""
from __future__ import annotations

import hashlib
import platform
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def text_bytes(p: Path) -> bytes:
    """File bytes with Windows line endings normalised, so a git checkout on Windows (CRLF) hashes the same as Linux."""
    return p.read_bytes().replace(b"\r\n", b"\n")


def code_hash() -> str:
    files = sorted(list((ROOT / "propfarm").rglob("*.py")) + [ROOT / "main.py"])
    h = hashlib.sha256()
    for f in files:
        h.update(f.relative_to(ROOT).as_posix().encode())
        h.update(text_bytes(f))
    return h.hexdigest()[:16]


def config_hashes() -> dict:
    return {p.name: sha(text_bytes(p))[:16] for p in sorted((ROOT / "config").glob("*.yaml"))}


def data_hash(df: pd.DataFrame) -> str:
    h = hashlib.sha256()
    h.update(np.asarray(df.index.asi8 if hasattr(df.index, "asi8") else df.index.values).tobytes())
    for c in ("open", "high", "low", "close"):
        if c in df:
            h.update(df[c].to_numpy(np.float64).tobytes())
    return h.hexdigest()[:16]


def git_state() -> dict:
    try:
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, timeout=5)
        dirty = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True, timeout=5)
        return {"commit": head.stdout.strip() or None, "dirty": bool(dirty.stdout.strip())}
    except Exception:
        return {"commit": None, "dirty": None}


def environment() -> dict:
    import numba, scipy
    return {"python": sys.version.split()[0], "platform": platform.platform(), "numpy": np.__version__,
            "pandas": pd.__version__, "scipy": scipy.__version__, "numba": numba.__version__}

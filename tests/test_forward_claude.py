"""Claude-calls forward grader: calls count only if written before the 18:00 ET entry, long/short/flat graded against
always-long with the research engine, frozen early-stop / decision rule."""
import importlib.util
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

_spec = importlib.util.spec_from_file_location("fwdclaude", Path(__file__).resolve().parents[1] / "scripts" / "forward_claude.py")
G = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(G)

S = pd.Timestamp("2026-10-06")                    # Tuesday; entry Mon 2026-10-05 18:00 ET = 22:00 UTC


def _m1(drift: float) -> pd.DataFrame:
    a, b = G.entry_exit(S)
    idx = pd.date_range(a, b + pd.Timedelta(minutes=30), freq="1min")
    px = 20000 + drift * np.arange(len(idx))
    return pd.DataFrame({"open": px, "high": px + 1, "low": px - 1, "close": px, "volume": 10.0}, index=idx)


def _call(tmp: Path, direction="short", conf=3, made="2026-10-05T21:00:00Z", mtime_utc="2026-10-05 21:05") -> Path:
    p = tmp / f"{S:%Y-%m-%d}.json"
    p.write_text(json.dumps({"session": f"{S:%Y-%m-%d}", "direction": direction, "confidence": conf,
                             "reason": "test", "made_utc": made}))
    t = pd.Timestamp(mtime_utc, tz="UTC").timestamp()
    os.utime(p, (t, t))
    return p


def test_late_and_invalid_calls(tmp_path):
    ok = G.parse_call(_call(tmp_path))
    assert ok["valid"] and not ok["late"] and ok["direction"] == "short"
    late_file = G.parse_call(_call(tmp_path, mtime_utc="2026-10-05 22:01"))      # written after the 18:00 ET entry
    assert late_file["valid"] and late_file["late"]
    late_made = G.parse_call(_call(tmp_path, made="2026-10-05T22:30:00Z"))
    assert late_made["late"]
    bad = G.parse_call(_call(tmp_path, direction="up"))
    assert not bad["valid"]


def test_grading_long_short_flat_vs_always_long():
    m1 = _m1(0.05)                                                   # steady rise: long wins
    lg = G.grade(S, "long", m1)
    sh = G.grade(S, "short", m1)
    fl = G.grade(S, "flat", m1)
    assert lg["status"] == sh["status"] == fl["status"] == "filled"
    assert lg["long_net"] > 0 and lg["skill"] == 0
    assert sh["call_net"] < 0 and sh["skill"] < -lg["long_net"]      # short pays costs too
    assert fl["call_net"] == 0 and np.isclose(fl["skill"], -lg["long_net"])


def test_no_data_when_entry_bar_missing():
    m1 = _m1(0.05).iloc[30:]                                          # starts 30 min after 18:00 ET
    assert G.grade(S, "long", m1)["status"] == "no_data"


def test_frozen_rule():
    def out(skills):
        n = len(skills)
        return pd.DataFrame({"session": [f"2027-01-{i:02d}" if i < 29 else f"2027-{2 + i // 28:02d}-01" for i in range(1, n + 1)],
                             "status": "filled", "skill": skills, "call_net": skills, "long_net": 0.0})
    rng = np.random.default_rng(0)
    bad = out(rng.normal(-30, 50, 40))
    assert G.evaluate(bad)["verdict"].startswith("NO SKILL")
    good = out(rng.normal(40, 50, 60))
    assert G.evaluate(good)["verdict"].startswith("PROMISING")
    flat = out(rng.normal(0, 50, 60) * 0 + np.tile([1.0, -1.0], 30))
    assert G.evaluate(flat)["verdict"].startswith("NO EVIDENCE")
    assert G.evaluate(out(rng.normal(40, 50, 10)))["verdict"] == "RUNNING"

"""Forward paper logger for rule 1213: decisions only from final closes before the session, roll weeks skipped,
fills through the research engine, append-only files, idempotent re-runs."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

from tests.synth import make

_spec = importlib.util.spec_from_file_location("fwd1213", Path(__file__).resolve().parents[1] / "scripts" / "forward_1213.py")
F = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(F)


def _daily(values, dates):
    return pd.DataFrame({"open": values, "high": values, "low": values, "close": values, "volume": 1.0},
                        index=pd.DatetimeIndex(dates).tz_localize("UTC"))


def test_decide_uses_only_final_closes_before_the_session():
    dates = pd.bdate_range("2020-01-01", "2021-04-30")
    vix = _daily(np.r_[np.full(len(dates) - 1, 15.0), 30.0], dates)          # last close = highest of the year
    idx = _daily(np.linspace(100, 200, len(dates)), dates)                     # rising: above its 50-day average
    S = pd.Timestamp("2021-05-03")                                             # Monday; previous NYSE day Fri 04-30
    late = pd.Timestamp("2021-04-30 21:00", tz="UTC")                          # 17:00 ET Friday: close is final
    d = F.decide(S, vix, idx, late)
    assert d["signal"] and d["vix_rank"] == 1.0 and d["idx_close"] > d["idx_ma50"]
    assert F.decide(S, vix, idx, pd.Timestamp("2021-04-30 17:00", tz="UTC")) is None   # 13:00 ET: partial bar
    assert F.decide(pd.Timestamp("2021-05-05"), vix, idx, late) is None               # needs Tuesday's close
    calm = _daily(np.r_[np.full(len(dates) - 1, 15.0), 10.0], dates)
    assert not F.decide(S, calm, idx, late)["signal"]


def test_contracts_roll_window_and_entry_exit():
    # Dec 2026 expiry = Fri 12-18 -> hold Dec until 12-09, March 2027 from 12-10 (8 days before expiry)
    assert F.contract_ticker("NQ", pd.Timestamp("2026-10-15")) == "NQZ26.CME"
    assert F.contract_ticker("ES", pd.Timestamp("2026-12-09")) == "ESZ26.CME"
    assert F.contract_ticker("RTY", pd.Timestamp("2026-12-10")) == "RTYH27.CME"
    assert F.roll_window(pd.Timestamp("2026-12-06")) and F.roll_window(pd.Timestamp("2026-12-21"))
    assert not F.roll_window(pd.Timestamp("2026-12-05")) and not F.roll_window(pd.Timestamp("2026-10-15"))
    a, b = F.entry_exit(pd.Timestamp("2026-10-05"))                            # Monday session
    assert str(a.tz_convert("America/New_York")) == "2026-10-04 18:00:00-04:00"
    assert str(b.tz_convert("America/New_York")) == "2026-10-05 09:25:00-04:00"


def test_fill_matches_the_engine_and_costs():
    m1, _ = make(days=40, start="2021-03-01", seed=2)
    r = F.fill(pd.Timestamp("2021-03-10"), m1, "MNQ")
    assert r["status"] == "filled" and np.isclose(r["net"], r["gross"] - r["costs"]) and r["costs"] > 0
    et = pd.Timestamp(r["entry_time"]).tz_convert("America/New_York")
    assert (et.hour, et.minute, et.day) == (18, 0, 9)
    assert F.fill(pd.Timestamp("2021-06-10"), m1, "MNQ")["status"] == "no_data"


def test_main_is_append_only_and_idempotent(tmp_path, monkeypatch):
    m1, _ = make(days=60, start="2021-03-01", seed=3)
    dates = pd.bdate_range("2020-01-01", "2021-05-28")
    vix = _daily(np.r_[np.full(len(dates) - 60, 15.0), np.linspace(20, 40, 60)], dates)
    idx = _daily(np.linspace(100, 200, len(dates)), dates)
    monkeypatch.setattr(F, "OUT", tmp_path)
    monkeypatch.setattr(F, "DECISIONS", tmp_path / "d.csv")
    monkeypatch.setattr(F, "OUTCOMES", tmp_path / "o.csv")
    monkeypatch.setattr(F, "START", pd.Timestamp("2021-04-05"))
    monkeypatch.setattr(F, "VERDICT", tmp_path / "v.json")
    monkeypatch.setattr(F, "LOCK", tmp_path / "lock")
    monkeypatch.setattr(F, "_yahoo", lambda t, i, p: m1 if i == "1m" else (vix if t == "^VIX" else idx))
    now = pd.Timestamp("2021-04-09 22:00", tz="UTC")                           # Friday 18:00 ET
    F.main(now)
    d1, o1 = pd.read_csv(tmp_path / "d.csv"), pd.read_csv(tmp_path / "o.csv")
    assert set(d1["market"]) == {"NQ", "ES", "RTY"} and d1["signal"].all() and not d1.duplicated(["session", "market"]).any()
    assert pd.Timestamp("2021-04-12") in set(pd.to_datetime(d1["session"]))  # Monday decided on Friday, not late
    assert not d1.loc[pd.to_datetime(d1["session"]) == "2021-04-12", "late"].any()
    assert (o1["status"] == "filled").all() and len(o1) == 3 * 5                  # Mon-Fri sessions, 3 markets
    F.main(now)                                                                 # re-run: nothing duplicated
    assert len(pd.read_csv(tmp_path / "d.csv")) == len(d1) and len(pd.read_csv(tmp_path / "o.csv")) == len(o1)
    assert "paper trades filled: 15 / 60 needed (5 nights)" in (tmp_path / "paper_1213_scorecard.txt").read_text()
    assert set(o1["feed"]) == {"NQM21.CME", "ESM21.CME", "RTYM21.CME"}          # explicit contracts, not =F


def _outs(nets, per_session=3):
    rows, S = [], pd.Timestamp("2027-01-04")
    for k, x in enumerate(nets):
        rows.append({"session": S + pd.Timedelta(days=k // per_session), "market": ["ES", "NQ", "RTY"][k % per_session],
                     "status": "filled", "net": x})
    return pd.DataFrame(rows)


def test_decision_rule_uses_nights_stops_early_and_decides_at_60():
    now = pd.Timestamp("2027-06-01", tz="UTC")
    rng = np.random.default_rng(0)
    assert F.evaluate(_outs(rng.normal(5, 20, 45)), now)["verdict"] == "RUNNING"
    ev = F.evaluate(_outs(np.r_[rng.normal(40, 10, 60), rng.normal(-500, 1, 30)]), now)
    assert ev["verdict"].startswith("PROMISING") and ev["trades"] == 60        # later trades never change it
    bad = F.evaluate(_outs(rng.normal(-30, 10, 33)), now)
    assert bad["verdict"].startswith("DEAD (early stop") and bad["trades"] == 30
    same = _outs(np.repeat(rng.normal(10, 50, 20), 3))                         # 3 identical markets per night
    assert F.evaluate(same, now)["nights"] == 20 and F.evaluate(same, now)["trades"] == 60


def test_verdict_latches(tmp_path, monkeypatch):
    monkeypatch.setattr(F, "VERDICT", tmp_path / "v.json")
    now = pd.Timestamp("2027-06-01", tz="UTC")
    out = _outs(np.random.default_rng(1).normal(-30, 10, 33))
    F.scorecard(pd.DataFrame(columns=F.DEC_COLS), out, now)
    good = _outs(np.full(90, 50.0) + np.random.default_rng(2).normal(0, 5, 90))
    card = F.scorecard(pd.DataFrame(columns=F.DEC_COLS), good, now)
    assert "DEAD (early stop" in card and "latched" in card

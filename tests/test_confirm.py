"""One-look vault confirmation (synthetic data with a planted edge; tmp vault log, ledger and outputs)."""
from __future__ import annotations

import json

import pytest
import yaml

from propfarm.engine import vault as vault_mod
from propfarm.lab import confirm, ledger
from tests.synth import make


@pytest.fixture()
def setup(tmp_path, monkeypatch):
    monkeypatch.setattr(vault_mod, "LOG", tmp_path / "vault_log.json")
    cands = {"planted": {"hypothesis": "late-day momentum planted in synthetic data",
                         "components": ["intraday_momentum@v2"], "symbol": "MNQ", "pick": "next_walk_forward_fold",
                         "pass_bar": {"daily_t_ge": 2.0, "net_gt": 0.0, "eval_gate": "kill_criteria"}},
             "again": {"hypothesis": "reuses a spent family", "components": ["intraday_momentum@v2", "open_fade@v2"],
                       "symbol": "MNQ", "pick": "next_walk_forward_fold",
                       "pass_bar": {"daily_t_ge": 2.0, "net_gt": 0.0, "eval_gate": "kill_criteria"}}}
    cp = tmp_path / "candidates.yaml"
    cp.write_text(yaml.safe_dump(cands))
    m1, d1 = make(days=900, edge=0.6, seed=3)
    vstart = str(m1.index[-1].tz_convert("America/New_York").normalize().date() - __import__("datetime").timedelta(days=200))
    kw = dict(m1_all=m1, d1_all=d1, vault_start=vstart, cand_path=cp, out_root=tmp_path / "out",
              ledger_root=tmp_path / "ledger", progress=lambda *a: None)
    return kw, tmp_path


def test_confirm_needs_explicit_one_look(setup):
    kw, _ = setup
    with pytest.raises(RuntimeError, match="one-look"):
        confirm.confirm("planted", one_look=False, **kw)


def test_confirm_runs_once_logs_everything_and_spends_the_families(setup):
    kw, tmp = setup
    res = confirm.confirm("planted", one_look=True, **kw)
    assert res["verdict"] in ("CONFIRMED", "NOT CONFIRMED")
    comp = res["components"]["intraday_momentum@v2"]
    assert comp["action"] == "trade" and res["basket"]["net"] > 0      # the planted edge is found out of sample
    log = json.loads((tmp / "vault_log.json").read_text())
    assert log[0]["candidate_id"] == "planted" and log[0]["definition_hash"] == res["definition_hash"]
    assert (tmp / "out" / "planted" / "report.md").exists()
    assert ledger.read(ledger.VERDICTS, tmp / "ledger")[-1]["family"] == "confirm:planted"
    with pytest.raises(RuntimeError, match="one look only"):
        confirm.confirm("planted", one_look=True, **kw)
    with pytest.raises(RuntimeError, match="already touched the vault"):
        confirm.confirm("again", one_look=True, **kw)


def test_eval_gate_counts_concurrent_positions_against_the_contract_limit():
    import pandas as pd
    from propfarm.farm import simulator as farm
    R = farm.load_rules("lucid_pro_50k")
    df = pd.DataFrame({"pnl": 10.0, "low": 0.0}, index=pd.date_range("2025-01-01", periods=200, freq="B"))
    g = farm.eval_gate(df, R, sizes_micros=[5, 10, 13, 14, 20, 40], horizon_days=60, concurrent=3)
    assert set(g["by_size"]) == {5, 10, 13}                              # 14 x 3 = 42 > 40 micros


def test_log_holds_the_full_result_and_frozen_spec_is_checked(setup, monkeypatch):
    kw, tmp = setup
    res = confirm.confirm("planted", one_look=True, **kw)
    log = json.loads((tmp / "vault_log.json").read_text())
    assert log[0]["result"]["verdict"] == res["verdict"] and "fingerprints" in log[0]["result"]
    assert not (tmp / "vault_log.lock").exists()                        # lock released


def test_refuses_when_a_component_spec_drifted(setup, monkeypatch):
    kw, tmp = setup
    from propfarm.lab import prereg
    pre = tmp / "prereg"
    pre.mkdir()
    (pre / "intraday_momentum@v2.json").write_text(json.dumps({"spec_hash": "not-the-same"}))
    monkeypatch.setattr(prereg, "PREREG", pre)
    with pytest.raises(RuntimeError, match="spec changed"):
        confirm.confirm("planted", one_look=True, **kw)
    assert not (tmp / "vault_log.json").exists()                        # nothing opened

"""Research-framework guarantees (audit 2026-09-25): lookahead, execution realism, vault, ledger, prereg freeze,
walk-forward, verdicts, reproducibility. Synthetic data only - real data stays out of tests."""
from __future__ import annotations

import json
import random

import numpy as np
import pandas as pd
import pytest
import yaml

from propfarm.engine import vault as vault_mod
from propfarm.engine.fast import Market
from propfarm.lab import ledger, pipeline, prereg
from propfarm.lab.audit import audit, audit_engine, cutoffs
from propfarm.lab.execution import ExecutionModel
from propfarm.lab.registry import FAMILIES, Context, Family
from propfarm.strategies.common import frame
from tests.synth import make, make_ext

WF_SMALL = {"walk_forward": {"train_days": 200, "val_days": 40, "test_days": 40},
            "selection": {"score": "t_stat", "min_train_trades": 30, "min_val_trades": 5, "val_rule": "expectancy_gt_0"},
            "nulls": {"reps": 30, "seed": 7}}


@pytest.fixture(scope="module")
def small():
    return make(days=90, seed=4)


@pytest.fixture(scope="module")
def edge_data():
    return make(days=420, edge=0.8, seed=11)


@pytest.fixture
def lab_dirs(tmp_path):
    r = tmp_path / "research.yaml"
    r.write_text(yaml.safe_dump(WF_SMALL))
    k = tmp_path / "kill.yaml"
    k.write_text(prereg.KILL.read_text())
    return {"research_path": r, "kill_path": k, "ledger_root": tmp_path / "ledger", "prereg_root": tmp_path / "prereg",
            "runs_root": tmp_path / "runs"}


# ---------------------------------------------------------------- 1. lookahead
def test_all_families_pass_lookahead_audit(small):
    ctx = Context(*small, make_ext(small[1], sorted({n for f in FAMILIES.values() for n in f.ext})))
    random.seed(0)
    cases = [(f, p) for f in FAMILIES.values() for p in random.sample(f.variants(), 2)]
    assert audit(cases, ctx, cutoffs(ctx, n_random=4)) == []


def test_audit_catches_planted_cheats(small):
    ctx = Context(*small)

    def peek_bar(c, p):  # decides at 15:30 with the 15:30 bar's close
        D = c.days
        px, t = D.open_at("15:31"), D.ts("15:30")
        return frame([{"time": t[k], "direction": 1, "entry": "market", "stop": px[k] - 50, "target": px[k] + 50}
                      for k in range(len(t)) if px[k] == px[k]])

    def peek_today_daily(c, p):  # uses today's (unfinished) daily close
        cl = c.d1["close"].copy()
        cl.index = cl.index.tz_localize(None)
        D = c.days
        v, t = cl.reindex(D.days).to_numpy(), D.ts("10:00")
        return frame([{"time": t[k], "direction": 1, "entry": "market", "stop": v[k] - 100, "target": v[k] + 100}
                      for k in range(len(t)) if v[k] == v[k]])

    cheats = [Family("cheat_bar", 0, "", {"x": [1]}, peek_bar), Family("cheat_daily", 0, "", {"x": [1]}, peek_today_daily)]
    fails = audit([(c, {}) for c in cheats], ctx, cutoffs(ctx, n_random=4))
    assert any("cheat_bar" in f for f in fails) and any("cheat_daily" in f for f in fails)


def test_engine_has_no_lookahead_with_trailing_and_time_exits(small):
    m1, d1 = small
    ctx = Context(m1, d1)
    sig = FAMILIES["orb"].signals(ctx, {"or_min": 15, "until": "12:00", "stop": "or", "target": "none",
                                        "exit": "15:55", "trail": "r1", "vol": "none"})
    assert audit_engine(Market(m1), m1, sig, ExecutionModel.load("MNQ"), cutoffs(ctx, n_random=8, seed=3)) == []


# ---------------------------------------------------------------- 2. execution realism
def test_execution_costs_by_order_type_and_session():
    em = ExecutionModel.load("MNQ")
    t = pd.DataFrame({
        "entry_time": pd.to_datetime(["2025-06-10 14:00", "2025-06-10 02:00"], utc=True),   # RTH, overnight
        "exit_time": pd.to_datetime(["2025-06-10 15:00", "2025-06-10 03:00"], utc=True),
        "direction": [1, 1], "entry_price": [100.0, 100.0], "exit_price": [110.0, 90.0], "qty": [1, 1],
        "entry_kind": ["stop", "market"], "exit_reason": ["target", "stop"], "risk_pts": [10.0, 10.0], "mae_pts": [0.0, 10.0]})
    r = em.apply(t)
    # RTH stop entry: half spread 0.5 tick + 1 tick stop slip; target exit: 0 -> 1.5 ticks = $0.75
    # ETH market entry: half of 2-tick spread = 1 tick; ETH stop exit: 1 + 1 = 2 ticks -> 3 ticks = $1.50
    assert r.spread_slip.tolist() == pytest.approx([0.75, 1.5])
    assert r.commission.tolist() == pytest.approx([1.7, 1.7])
    assert r.gross_pnl.tolist() == [20.0, -20.0]
    assert (r.net_pnl == r.gross_pnl - r.spread_slip - r.commission).all()
    stressed = em.apply(t, mult=1.5)
    assert stressed.costs.tolist() == pytest.approx((r.costs * 1.5).tolist())


# ---------------------------------------------------------------- 3. vault
def test_vault_data_never_reaches_the_search(edge_data, lab_dirs):
    m1, d1 = edge_data
    cut = str(pd.DatetimeIndex(m1.index).tz_convert("America/New_York")[len(m1) * 3 // 4].date())
    ev = pipeline.evaluate(FAMILIES["intraday_momentum"], m1, d1, vault_start=cut, progress=lambda *a: None, **lab_dirs)
    assert ev["provenance"]["research_range"][1] < cut
    for f in lab_dirs["runs_root"].glob("*/oos_trades.csv"):
        oos = pd.read_csv(f)
        assert (pd.to_datetime(oos.entry_time, utc=True) < pd.Timestamp(cut, tz="UTC")).all()
    # the search itself never simulated a vault day: every ledger trial was computed on pre-vault data only
    man = json.loads(next(lab_dirs["runs_root"].glob("*/manifest.json")).read_text())
    assert man["vault_start"] == cut


def test_vault_opening_is_one_look_and_logged(tmp_path, monkeypatch):
    monkeypatch.setattr(vault_mod, "LOG", tmp_path / "vault_log.json")
    vault_mod.record_opening("orb@v1#abc", "orb@v1", {"x": 1}, {"verdict": "FAIL"})
    with pytest.raises(RuntimeError, match="one look"):
        vault_mod.record_opening("orb@v1#abc", "orb@v1", {"x": 1}, {"verdict": "PASS"})
    assert len(json.loads((tmp_path / "vault_log.json").read_text())) == 1


# ---------------------------------------------------------------- 4 + 10. ledger and frozen criteria
def test_ledger_counts_every_rerun_and_prereg_freezes_criteria(edge_data, lab_dirs):
    m1, d1 = edge_data
    fam = FAMILIES["intraday_momentum"]
    for _ in range(2):
        pipeline.evaluate(fam, m1, d1, vault_start="2099-01-01", progress=lambda *a: None, **lab_dirs)
    tot = ledger.totals(lab_dirs["ledger_root"])
    n_legacy = sum(L["n_variants"] for L in ledger.LEGACY)
    assert tot["trials_total"] >= n_legacy + 2 * len(fam.variants())       # reruns are new trials
    assert tot["family_evaluations"] == 2 + 2                              # 2 legacy + 2 runs
    # change the kill criteria after registration -> refuse to run
    kc = yaml.safe_load(lab_dirs["kill_path"].read_text())
    kc["pass_requires_all"]["oos_t_stat_ge"] = 1.0
    lab_dirs["kill_path"].write_text(yaml.safe_dump(kc))
    with pytest.raises(prereg.FrozenSpecError):
        pipeline.evaluate(fam, m1, d1, vault_start="2099-01-01", progress=lambda *a: None, **lab_dirs)


# ---------------------------------------------------------------- 5-9, 11, 12. walk-forward, diagnostics, verdict, provenance
def test_planted_edge_is_found_with_full_evidence(edge_data, lab_dirs):
    m1, d1 = edge_data
    ev = pipeline.evaluate(FAMILIES["intraday_momentum"], m1, d1, vault_start="2099-01-01", progress=lambda *a: None, **lab_dirs)
    assert ev["n_folds"] >= 3 and ev["oos"]["expectancy"] > 0
    assert set(ev["nulls"]) == {"day_shuffle", "random_direction", "time_shift"}
    assert ev["robustness_frac"] == ev["robustness_frac"]
    assert {"volatility", "trend_20d", "session", "year"} <= set(ev["regimes"]["dimension"])
    assert set(ev["ablations"]) == set(FAMILIES["intraday_momentum"].ablations)
    assert ev["verdict"] in ("PASS", "INCONCLUSIVE")
    assert set(ev["money_gate"]) == {"lucid_pro_50k", "lucid_pro_50k_owner"}      # kill criteria v5 gate computed
    man = json.loads(next(lab_dirs["runs_root"].glob("*/manifest.json")).read_text())
    for k in ("code_hash", "config_hashes", "data_hash_m1", "data_hash_d1", "research_range", "vault_start",
              "execution", "null_seed", "spec_hash", "environment"):
        assert k in man
    assert "report.md" in [p.name for p in next(lab_dirs["runs_root"].iterdir()).iterdir()]


def test_verdict_rules_are_mechanical():
    kc = yaml.safe_load(prereg.KILL.read_text())
    base = {"oos": {"trades": 300, "expectancy": 20.0, "t_stat": 3.0, "profit_factor": 1.5},
            "cost_stress": {"multiplier": 1.5, "expectancy": 15.0}, "nulls": {"a": 0.99, "b": 0.97},
            "robustness_frac": 0.8, "folds_positive_frac": 0.8, "n_folds_traded": 5, "dsr": 0.97,
            "regimes": pd.DataFrame(columns=["dimension", "regime", "trades", "t_stat"]),
            "eval_gate": {p: {"best_size": 6, "pass_rate": 0.5, "fail_rate": 0.3, "evals": 200}
                          for p in kc["lucid"]["profiles"]},
            "money_gate": {p: {"size": 6, "policy": "cap", "ev_per_eval": 800.0, "p_pass": 0.5}
                           for p in kc["lucid"]["profiles"]}}
    assert pipeline.verdict(base, kc)[0] == "PASS"
    assert pipeline.verdict({**base, "dsr": 0.6}, kc)[0] == "INCONCLUSIVE"
    assert pipeline.verdict({**base, "oos": {**base["oos"], "trades": 40}}, kc)[0] == "INCONCLUSIVE"
    assert pipeline.verdict({**base, "nulls": {"a": 0.5}}, kc)[0] == "FAIL"
    assert pipeline.verdict({**base, "cost_stress": {"multiplier": 1.5, "expectancy": -1.0}}, kc)[0] == "FAIL"
    bad = pd.DataFrame([{"dimension": "volatility", "regime": "high", "trades": 60, "t_stat": -2.5}])
    v, reasons, _ = pipeline.verdict({**base, "regimes": bad}, kc)
    assert v == "FAIL" and "catastrophic regime" in reasons[0]


def test_prereg_hash_ignores_windows_line_endings(tmp_path):
    from propfarm.lab import prereg
    from propfarm.lab.registry import FAMILIES
    fam = FAMILIES["orb"]
    k_lf, r_lf = tmp_path / "k.yaml", tmp_path / "r.yaml"
    k_lf.write_bytes(prereg.KILL.read_bytes().replace(b"\r\n", b"\n"))
    r_lf.write_bytes(prereg.RESEARCH.read_bytes().replace(b"\r\n", b"\n"))
    k_crlf, r_crlf = tmp_path / "k2.yaml", tmp_path / "r2.yaml"
    k_crlf.write_bytes(k_lf.read_bytes().replace(b"\n", b"\r\n"))
    r_crlf.write_bytes(r_lf.read_bytes().replace(b"\n", b"\r\n"))
    a, b = prereg.current(fam, k_lf, r_lf), prereg.current(fam, k_crlf, r_crlf)
    assert a["kill_criteria_hash"] == b["kill_criteria_hash"]
    assert a["research_config_hash"] == b["research_config_hash"]


def test_time_shift_null_does_not_see_the_future():
    """Random walk => no edge, so a placebo must average about -costs. Trades go in the direction of the PAST
    2 hours and hold 2 hours. A null that moved these entries EARLIER (keeping direction) would overlap the move
    that decided the direction and average strongly positive - the bug found on real ORB data on 2026-09-26."""
    from propfarm.data.sessions import ET, trading_day
    from propfarm.engine.fast import Market, simulate_fast
    from propfarm.lab.execution import ExecutionModel
    from propfarm.lab.pipeline import _null_runs
    m1, _ = make(days=200, seed=11)
    mkt, em = Market(m1), ExecutionModel.load("MNQ")
    c = m1["close"]
    et = m1.index.tz_convert(ET)
    at = m1.index[(et.hour == 12) & (et.minute == 0)]
    past = c.shift(1).reindex(at).to_numpy() - c.shift(121).reindex(at).to_numpy()
    d = np.sign(past)
    ok = np.isfinite(d) & (d != 0)
    px = c.shift(1).reindex(at).to_numpy()
    sig = pd.DataFrame({"direction": d[ok].astype(int), "entry": "market", "stop": px[ok] - d[ok] * 500,
                        "target": px[ok] + d[ok] * 500, "max_hold": 120}, index=at[ok])
    t = simulate_fast(mkt, sig, em)
    assert len(t) > 150
    days = pd.Index(sorted(set(trading_day(pd.DatetimeIndex(t["entry_time"])))))
    null = _null_runs("time_shift", t, days, mkt, em, reps=20, seed=3)
    assert np.nanmean(null) < 0.5, f"time_shift null averages ${np.nanmean(null):.2f}/trade on a random walk"


def test_noise_area_band_survives_holiday_half_days():
    """A half-day (no afternoon bars) must not blank the noise band for the following weeks."""
    from propfarm.data.sessions import ET
    from propfarm.lab.registry import FAMILIES, Context
    m1, d1 = make(days=160, seed=4)
    et = m1.index.tz_convert(ET)
    days = sorted(set(et.normalize()))
    halfs = [days[i] for i in (40, 70, 100)]
    cut = pd.Series(False, index=m1.index)
    for h in halfs:                                             # drop 13:00-17:00 ET on those days
        cut |= (et.normalize() == h) & (et.hour >= 13) & (et.hour < 17)
    m1h = m1[~cut.to_numpy()]
    fam = FAMILIES["noise_area"]
    p = {"lookback": 20, "mult": 1.0, "check": 30, "stop": "open", "vol": "none"}
    late = lambda m: (lambda s: (s.index.tz_convert(ET).hour >= 13).sum())(fam.signals(Context(m, d1), p))
    assert late(m1h) >= 0.8 * late(m1)

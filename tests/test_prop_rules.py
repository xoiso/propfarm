"""LucidPro evaluation rules as HARD constraints (owner instruction 2026-09-26). The numbers are pinned so any
edit to config/firms.yaml is deliberate; re-verify against Lucid's site before any live eval."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
import yaml

from propfarm.farm import simulator as farm
from propfarm.lab import pipeline, prereg

OFFICIAL = {  # size: (target, max loss, lock trigger, lock level, DLL, micros) - Lucid help center 2026-09-26
    "lucid_pro_25k": (1250, 1000, 26100, 25100, None, 20),
    "lucid_pro_50k": (3000, 2000, 52100, 50100, 1200, 40),
    "lucid_pro_100k": (6000, 3000, 103100, 100100, 1800, 60),
    "lucid_pro_150k": (9000, 4500, 154600, 150100, 2700, 100),
}


@pytest.mark.parametrize("name,vals", OFFICIAL.items())
def test_official_lucidpro_numbers_are_pinned(name, vals):
    r = farm.load_rules(name)
    assert (r["profit_target"], r["max_loss"], r["lock_trigger"], r["lock_level"], r["daily_loss_limit"],
            r["max_contracts"]["micros"]) == vals
    assert r["consistency"] is None and r["source"] == "official"


def test_owner_stated_variant_matches_what_iso_said():
    r = farm.load_rules("lucid_pro_50k_owner")
    assert (r["profit_target"], r["max_loss"], r["lock_trigger"], r["consistency"]) == (3000, 2000, 53000, 0.5)


def test_mll_trails_closing_balance_not_intraday_highs():
    R = farm.load_rules("lucid_pro_50k")
    # day 1 runs up +1,800 intraday but closes +200: floor trails the CLOSE (48,200), not the intraday high
    pnl, low = np.array([200.0, -2150.0]), np.array([0.0, -2150.0])
    assert farm.run_eval(pnl, low, {**R, "daily_loss_limit": None}).status == "FAILED"   # 50,200-2,150 <= 48,200


def test_dll_is_a_session_lockout_not_a_failure():
    R = farm.load_rules("lucid_pro_50k")                        # DLL 1,200, MLL 2,000
    r = farm.run_eval(np.array([+800.0, 0.0]), np.array([-1500.0, 0.0]), R)   # would have recovered to +800
    assert r.status != "FAILED" and r.profit == pytest.approx(-1200)          # flattened at -1,200, no recovery
    # without the DLL the same -2,050 slide would breach the 48,000 floor; the lockout stops it at -1,200
    assert farm.run_eval(np.array([0.0]), np.array([-2050.0]), {**R, "daily_loss_limit": None}).status == "FAILED"
    assert farm.run_eval(np.array([0.0]), np.array([-2050.0]), R).status != "FAILED"


def test_lock_point_official_vs_owner():
    off, own = farm.load_rules("lucid_pro_50k"), farm.load_rules("lucid_pro_50k_owner")
    for R in (off, own):
        R["daily_loss_limit"] = None
    # +2,200 EOD (52,200): official locks the floor at 50,100; owner rule keeps trailing (floor 50,200)
    pnl, low = np.array([2200.0, 0.0]), np.array([0.0, -2050.0])      # day 2 dips to 50,150
    assert farm.run_eval(pnl, low, off).status != "FAILED"
    assert farm.run_eval(pnl, low, own).status == "FAILED"


def test_owner_consistency_delays_pass_official_does_not():
    off, own = farm.load_rules("lucid_pro_50k"), farm.load_rules("lucid_pro_50k_owner")
    pnl, low = np.array([2500.0, 300.0, 300.0, 300.0, 300.0, 300.0, 300.0, 300.0, 300.0]), np.zeros(9)
    assert farm.run_eval(pnl, low, off).days == 3            # 3,100 >= 3,000, no consistency rule
    assert farm.run_eval(pnl, low, own).days == 9            # needs 2,500 <= 50% of profit -> 5,000


def test_any_breach_in_a_backtest_fails_the_whole_run():
    R = farm.load_rules("lucid_pro_50k")
    days = pd.date_range("2024-01-01", periods=60, freq="B")
    ok = pd.DataFrame({"pnl": [120.0] * 60, "low": [-50.0] * 60}, index=days)
    h = farm.hard_constraint(ok, R)
    assert not h["breached"] and h["evals_passed"] >= 2               # consecutive evals keep running
    bad = ok.copy()
    bad.iloc[40] = [-1100.0, -1150.0]
    bad.iloc[41] = [-1100.0, -1150.0]
    h = farm.hard_constraint(bad, R)
    assert h["breached"] and h["breach_day"] == str(days[41].date())
    assert not farm.hard_constraint(ok, R, contracts_micros=41)["contracts_ok"]


def test_breach_forces_FAIL_verdict_even_if_everything_else_passes():
    kc = yaml.safe_load(prereg.KILL.read_text())
    ev = {"oos": {"trades": 300, "expectancy": 20.0, "t_stat": 3.0, "profit_factor": 1.5},
          "cost_stress": {"multiplier": 1.5, "expectancy": 15.0}, "nulls": {"a": 0.99}, "robustness_frac": 0.8,
          "folds_positive_frac": 0.8, "n_folds_traded": 5, "dsr": 0.97,
          "regimes": pd.DataFrame(columns=["dimension", "regime", "trades", "t_stat"]),
          "prop": {"lucid_pro_50k": {"breached": False}, "lucid_pro_50k_owner": {"breached": False}}}
    assert pipeline.verdict(ev, kc)[0] == "PASS"
    ev["prop"]["lucid_pro_50k_owner"] = {"breached": True, "breach_reason": "max loss hit intraday in eval #3",
                                         "breach_day": "2023-03-10", "evals_passed": 2}
    v, reasons, _ = pipeline.verdict(ev, kc)
    assert v == "FAIL" and "prop hard constraint" in reasons[0]


def test_kill_criteria_enforce_both_profiles():
    kc = yaml.safe_load(prereg.KILL.read_text())
    assert set(kc["prop_hard_constraints"]["profiles"]) == {"lucid_pro_50k", "lucid_pro_50k_owner"}

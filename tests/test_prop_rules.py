"""LucidPro evaluation rules as HARD constraints (owner instruction 2026-09-26). The numbers are pinned so any
edit to config/firms.yaml is deliberate; re-verify against Lucid's site before any live eval."""
from __future__ import annotations

import json
from pathlib import Path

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


def _kc_v3():
    """Kill criteria v3 as frozen in batch-4 preregistrations (any breach = FAIL) - kept for the record."""
    import json
    from pathlib import Path
    return json.loads((Path(prereg.PREREG) / "trend_day@v1.json").read_text())["kill_criteria"]


def _good_ev():
    return {"oos": {"trades": 300, "expectancy": 20.0, "t_stat": 3.0, "profit_factor": 1.5},
            "cost_stress": {"multiplier": 1.5, "expectancy": 15.0}, "nulls": {"a": 0.99}, "robustness_frac": 0.8,
            "folds_positive_frac": 0.8, "n_folds_traded": 5, "dsr": 0.97,
            "regimes": pd.DataFrame(columns=["dimension", "regime", "trades", "t_stat"]),
            "prop": {"lucid_pro_50k": {"breached": False}, "lucid_pro_50k_owner": {"breached": False}},
            "eval_gate": {p: {"best_size": 8, "pass_rate": 0.55, "fail_rate": 0.30, "evals": 300}
                          for p in ("lucid_pro_50k", "lucid_pro_50k_owner")},
            "money_gate": {p: {"size": 8, "policy": "cap", "ev_per_eval": 900.0, "p_pass": 0.5}
                           for p in ("lucid_pro_50k", "lucid_pro_50k_owner")}}


def _kc_v4():
    """Kill criteria v4 exactly as frozen into a v4 family's preregistration (iso_levels@v1)."""
    kc = json.loads((Path(prereg.PREREG) / "iso_levels@v1.json").read_text())["kill_criteria"]
    assert kc["version"] == 4
    return kc


def test_v4_breach_fails_the_eval_not_the_strategy():
    kc = _kc_v4()
    ev = _good_ev()
    ev["prop"]["lucid_pro_50k"] = {"breached": True, "breach_reason": "max loss", "breach_day": "2023-03-10",
                                   "evals_passed": 2}
    assert pipeline.verdict(ev, kc)[0] == "PASS"


def test_v4_eval_gate_blocks_pass_when_pass_rate_is_low_or_fails_dominate():
    kc = _kc_v4()
    ev = _good_ev()
    ev["eval_gate"]["lucid_pro_50k_owner"] = {"best_size": 5, "pass_rate": 0.30, "fail_rate": 0.60, "evals": 300}
    v, fails, gaps = pipeline.verdict(ev, kc)
    assert v == "INCONCLUSIVE" and not fails and any("below the 40% bar" in g for g in gaps)
    assert any("more evals failed" in g for g in gaps)
    ev = _good_ev()
    del ev["eval_gate"]["lucid_pro_50k"]
    assert pipeline.verdict(ev, kc)[0] == "INCONCLUSIVE"


def test_eval_gate_scales_size_and_respects_horizon_and_contract_limit():
    R = farm.load_rules("lucid_pro_50k")
    days = pd.date_range("2024-01-01", periods=300, freq="B")
    df = pd.DataFrame({"pnl": 40.0, "low": -10.0}, index=days)          # +$40/day at 1 micro
    g = farm.eval_gate(df, R, sizes_micros=[1, 2, 4, 50], horizon_days=60, start_every_days=5)
    assert 50 not in g["by_size"]                                       # above the 40-micro limit: not allowed
    assert g["by_size"][1]["pass_rate"] == 0.0                          # 75 days needed > 60-day horizon
    assert g["by_size"][2]["pass_rate"] == 1.0 and g["by_size"][2]["median_days_to_pass"] == 38
    assert g["best_size"] == 2                                          # ties go to the smaller size


def test_v3_breach_forces_FAIL_verdict_even_if_everything_else_passes():
    kc = _kc_v3()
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
    assert set(kc["lucid"]["profiles"]) == {"lucid_pro_50k", "lucid_pro_50k_owner"}
    assert kc["lucid"]["flat_by_et"] == "16:44"


# ---- Lucid session rule: flat by 16:45 ET (we leave at the 16:44 bar open) and before any early close ----
def _half_day_bars():
    """Day after Thanksgiving 2025: CME equity futures close 13:00 ET (18:00 UTC); reopen Sunday 18:00 ET."""
    import numpy as np
    a = pd.date_range("2025-11-28 17:40", "2025-11-28 17:59", freq="1min", tz="UTC")     # 12:40-12:59 ET
    b = pd.date_range("2025-11-30 23:00", "2025-11-30 23:30", freq="1min", tz="UTC")     # Sunday 18:00 ET reopen
    idx = a.append(b)
    px = 100 + np.arange(len(idx)) * 0.25
    return pd.DataFrame({"open": px, "high": px + 0.5, "low": px - 0.5, "close": px, "volume": 10.0}, index=idx)


def test_positions_close_before_a_holiday_early_close_in_both_engines():
    from propfarm.costs import load_cost
    from propfarm.engine.backtest import simulate
    from propfarm.engine.fast import Market, simulate_fast
    m1 = _half_day_bars()
    sig = pd.DataFrame({"direction": [1], "entry": ["market"], "stop": [90.0], "target": [1e9]},
                       index=pd.DatetimeIndex([pd.Timestamp("2025-11-28 17:45", tz="UTC")]))
    cost = load_cost("MNQ")
    for t in (simulate(m1, sig, cost), simulate_fast(Market(m1), sig, cost)):
        assert t.exit_reason.iloc[0] == "flat"
        assert t.exit_time.iloc[0] == pd.Timestamp("2025-11-28 17:59", tz="UTC")     # never held into Sunday


def test_no_entries_after_the_flat_time_and_calendar_survives_truncation():
    from propfarm.costs import load_cost
    from propfarm.engine.fast import Market, simulate_fast
    m1 = _half_day_bars()
    full = Market(m1)
    part = Market(m1[m1.index < pd.Timestamp("2025-11-28 17:55", tz="UTC")], early_close=full.early_close)
    assert list(full.early_close) == [pd.Timestamp("2025-11-28 17:59", tz="UTC")]
    assert not part.flat.any()                         # the half-day's last bar isn't in the truncated copy
    sig = pd.DataFrame({"direction": [1], "entry": ["market"], "stop": [90.0], "target": [1e9]},
                       index=pd.DatetimeIndex([pd.Timestamp("2025-11-28 17:59", tz="UTC")]))
    assert simulate_fast(full, sig, load_cost("MNQ")).empty    # an order can't fill on a flat bar


def test_early_close_detection_edge_cases():
    """Halts that end the trading day early are caught whatever hour trading resumes; normal halts are not."""
    from propfarm.engine.backtest import early_close_bars
    rng = lambda a, b: pd.date_range(a, b, freq="1min", tz="UTC")
    # 13:00 ET early close (18:00 UTC, EST) with first reopen bar at 19:30 ET, not 18:xx
    a = rng("2025-11-28 17:50", "2025-11-28 17:59").append(rng("2025-12-01 00:30", "2025-12-01 00:35"))
    assert list(early_close_bars(a)) == [pd.Timestamp("2025-11-28 17:59", tz="UTC")]
    # data stops at 08:00 ET and resumes next session: caught even though the halt starts before 09:00
    b = rng("2025-12-02 12:50", "2025-12-02 12:59").append(rng("2025-12-02 23:00", "2025-12-02 23:05"))
    assert list(early_close_bars(b)) == [pd.Timestamp("2025-12-02 12:59", tz="UTC")]
    # normal 17:00 halt and a normal weekend are not early closes
    c = rng("2025-12-02 21:50", "2025-12-02 21:59").append(rng("2025-12-02 23:00", "2025-12-02 23:05"))
    d = rng("2025-12-05 21:50", "2025-12-05 21:59").append(rng("2025-12-07 23:00", "2025-12-07 23:05"))
    assert len(early_close_bars(c)) == 0 and len(early_close_bars(d)) == 0
    # a mid-session gap that stays inside the same trading day is left alone
    e = rng("2025-12-02 15:00", "2025-12-02 15:10").append(rng("2025-12-02 16:30", "2025-12-02 16:40"))
    assert len(early_close_bars(e)) == 0


def test_market_order_filled_beyond_its_stop_books_the_loss_in_both_engines():
    """A market order whose fill opens past its stop is stopped out at once (costs paid), never silently dropped."""
    import numpy as np
    from propfarm.costs import load_cost
    from propfarm.engine.backtest import simulate
    from propfarm.engine.fast import Market, simulate_fast
    idx = pd.date_range("2025-06-10 14:00", periods=5, freq="1min", tz="UTC")
    px = np.array([100.0, 95.0, 95.0, 95.0, 95.0])                 # gaps 5 points down at the fill bar
    m1 = pd.DataFrame({"open": px, "high": px + 0.25, "low": px - 0.25, "close": px, "volume": 10.0}, index=idx)
    sig = pd.DataFrame({"direction": [1], "entry": ["market"], "stop": [98.0], "target": [110.0]},
                       index=pd.DatetimeIndex([idx[1]]))
    cost = load_cost("MNQ")
    for t in (simulate(m1, sig, cost), simulate_fast(Market(m1), sig, cost)):
        assert len(t) == 1 and t.exit_reason.iloc[0] == "stop" and t.entry_time.iloc[0] == t.exit_time.iloc[0]
        assert t.net_pnl.iloc[0] < 0


def test_sequential_readout_keeps_buying_evals_after_a_fail():
    rules = farm.load_rules("lucid_pro_50k")
    # +1000/day x3 passes; then -700/day x3 fails (trailing 2,000); then +1000/day x3 passes again
    p = [1000.0] * 3 + [-700.0] * 3 + [1000.0] * 3
    df = pd.DataFrame({"pnl": p, "low": np.minimum(p, 0.0)}, index=pd.date_range("2024-01-01", periods=9))
    r = farm.sequential(df, rules)
    assert (r["passed"], r["failed"]) == (2, 1)
    assert farm.hard_constraint(df, rules)["breached"]          # still reported (v4: information, not a verdict)


def test_v5_money_gate_decides_and_eval_gate_is_information_only():
    kc = yaml.safe_load(prereg.KILL.read_text())
    assert kc["version"] == 5 and "money_gate" in kc["lucid"]
    ev = _good_ev()
    ev["eval_gate"]["lucid_pro_50k"] = {"best_size": 5, "pass_rate": 0.30, "fail_rate": 0.60, "evals": 300}
    ev["prop"]["lucid_pro_50k"] = {"breached": True, "breach_reason": "max loss", "breach_day": "2023-03-10",
                                   "evals_passed": 2}
    assert pipeline.verdict(ev, kc)[0] == "PASS"                     # low pass rate + a breach: not decisive now
    ev["money_gate"]["lucid_pro_50k_owner"]["ev_per_eval"] = 120.0
    v, fails, gaps = pipeline.verdict(ev, kc)
    assert v == "INCONCLUSIVE" and not fails and any("below the $150 bar" in g for g in gaps)
    del ev["money_gate"]["lucid_pro_50k"]
    assert any("money gate could not be computed" in g for g in pipeline.verdict(ev, kc)[2])


def test_v5_edge_gates_unchanged_from_v4():
    kc5, kc4 = yaml.safe_load(prereg.KILL.read_text()), _kc_v4()
    for k in ("evidence_floor", "fail_if_any", "pass_requires_all"):
        assert kc5[k] == kc4[k]


def test_money_gate_respects_contract_limit_and_rewards_edge():
    from propfarm.farm import economics as E
    rng = np.random.default_rng(0)
    p = rng.normal(8.0, 60.0, 600)
    good = pd.DataFrame({"pnl": p, "low": np.minimum(p, 0) - np.abs(rng.normal(0, 20, 600))})
    bad = good.assign(pnl=good["pnl"] - 16.0, low=good["low"] - 16.0)
    g = E.money_gate(good, "lucid_pro_50k", sizes_micros=[1, 5, 14, 20, 40], concurrent=3, sims=2000)
    assert g["size"] in (1, 5) and all(int(k.split("/")[0]) * 3 <= 40 for k in g["by_size"])
    b = E.money_gate(bad, "lucid_pro_50k", sizes_micros=[1, 5, 14], concurrent=3, sims=2000)
    assert g["ev_per_eval"] > 150 > b["ev_per_eval"]

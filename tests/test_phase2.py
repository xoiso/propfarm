"""Phase 2 tests: fills, eval rules, metrics sanity, no-lookahead."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from propfarm.costs import load_cost
from propfarm.engine import metrics
from propfarm.engine.backtest import ExecConfig, simulate
from propfarm.farm import simulator as farm
from propfarm.strategies import sweep_reclaim as sr

COST = load_cost("MNQ")


def bars(prices, start="2025-06-10 14:00", freq="1min"):
    """prices: list of (open, high, low, close) in ET-afternoon trading hours."""
    idx = pd.date_range(pd.Timestamp(start, tz="UTC"), periods=len(prices), freq=freq)
    return pd.DataFrame(prices, columns=["open", "high", "low", "close"], index=idx).assign(volume=1.0)


def sig(t, d, stop, target, entry="market", level=None):
    return pd.DataFrame([{"direction": d, "entry": entry, "entry_level": level, "stop": stop, "target": target}],
                        index=[pd.Timestamp(t, tz="UTC")])


def test_stop_first_when_both_hit_same_bar():
    b = bars([(100, 100.5, 99.5, 100), (100, 110, 90, 100), (100, 100, 100, 100)])
    t = simulate(b, sig("2025-06-10 14:00", 1, 95, 105), COST)
    assert t.exit_reason.iloc[0] == "stop" and t.exit_price.iloc[0] == 95


def test_target_needs_trade_through():
    b = bars([(100, 100, 100, 100), (100, 105, 99, 104), (104, 105.25, 103, 105)])
    t = simulate(b, sig("2025-06-10 14:00", 1, 95, 105), COST)
    assert t.exit_reason.iloc[0] == "target" and t.exit_time.iloc[0] == b.index[2]  # bar 1 only touched 105


def test_stop_gap_fills_at_open():
    b = bars([(100, 101, 99, 100), (100, 101, 99, 100), (90, 91, 88, 89)])
    t = simulate(b, sig("2025-06-10 14:00", 1, 95, 110), COST)
    assert t.exit_price.iloc[0] == 90  # worse than the 95 stop


def test_stop_entry_expires_and_triggers():
    b = bars([(100, 100.5, 99.5, 100)] * 20 + [(100, 102, 100, 101.5)])
    cfg = ExecConfig(valid_bars=5)
    assert simulate(b, sig("2025-06-10 14:00", 1, 99, 105, "stop", 101), COST, cfg).empty
    b2 = bars([(100, 100.5, 99.5, 100), (100.5, 102, 100.5, 101.5), (101.5, 106, 101, 105.5)])
    t = simulate(b2, sig("2025-06-10 14:00", 1, 99, 105, "stop", 101), COST, cfg)
    assert t.entry_price.iloc[0] == 101 and t.exit_reason.iloc[0] == "target"


def test_flat_before_close():
    # 20:40 UTC = 16:40 ET (June, EDT). Lucid auto-flattens at 16:45 ET; we leave at the 16:44 bar open.
    b = bars([(100, 100.5, 99.5, 100)] * 10, start="2025-06-10 20:40")
    t = simulate(b, sig("2025-06-10 20:40", 1, 90, 120), COST)
    assert t.exit_reason.iloc[0] == "flat" and t.exit_time.iloc[0] == pd.Timestamp("2025-06-10 20:44", tz="UTC")


def test_costs_and_R():
    b = bars([(100, 100, 100, 100), (100, 110.5, 100, 110)])
    t = simulate(b, sig("2025-06-10 14:00", 1, 95, 110), COST)
    # +10 pts = $20 gross; slippage 2 x 0.125 pt = $0.50; commission $1.70
    assert t.gross_pnl.iloc[0] == 20 and t.net_pnl.iloc[0] == pytest.approx(17.8)
    assert t.R.iloc[0] == pytest.approx(17.8 / 10)


RULES = farm.load_rules("lucid_50k_flex")


def test_eval_pass_needs_consistency():
    # One $3,200 day then small days: target hit on day 1 but 100% consistency -> must keep going.
    r = farm.run_eval(np.array([3200] + [400] * 10), np.zeros(11), RULES)
    assert r.status == "PASSED" and r.days == 9  # needs total profit >= 6,400 so 3,200 is <= 50%
    r2 = farm.run_eval(np.array([3200]), np.zeros(1), RULES)
    assert r2.status == "INCOMPLETE"


def test_eval_intraday_breach_and_trailing_lock():
    assert farm.run_eval(np.array([0.0]), np.array([-2000.0]), RULES).status == "FAILED"
    # +1,500 EOD -> floor trails up to 49,500 and stays there; -1,000 day (50,500); then an intraday
    # -1,000 touches 49,500 -> breach. With no trailing (floor 48,000) this would have survived.
    r = farm.run_eval(np.array([1500, -1000, 0]), np.array([0, -1000, -1000]), RULES)
    assert r.status == "FAILED" and r.days == 3
    # Reach 52,100 EOD -> floor locks at 50,100; a later -1,900 day (to 50,200) survives.
    r = farm.run_eval(np.array([1050, 1050, -1900, 100]), np.zeros(4), RULES)
    assert r.status != "FAILED"


def test_pbo_noise_vs_signal():
    rng = np.random.default_rng(0)
    noise = pd.DataFrame(rng.normal(0, 1, (400, 20)))
    assert 0.3 <= metrics.pbo_cscv(noise) <= 0.8
    sig_ = noise.copy()
    sig_[0] += 0.5  # one variant genuinely better
    assert metrics.pbo_cscv(sig_) < 0.1


def test_deflated_sharpe_penalises_trials():
    rng = np.random.default_rng(1)
    x = pd.Series(rng.normal(0.08, 1, 250))
    assert metrics.deflated_sharpe(x, 1) > metrics.deflated_sharpe(x, 500, rng.normal(0, 0.06, 500))


def test_strategy_has_no_lookahead():
    """Signals up to time T must not change when later bars are added."""
    rng = np.random.default_rng(3)
    idx15 = pd.date_range("2025-06-02 13:00", periods=1500, freq="15min", tz="UTC")
    c = 20000 + np.cumsum(rng.normal(0, 8, len(idx15)))
    o = np.r_[c[0], c[:-1]]
    m15 = pd.DataFrame({"open": o, "high": np.maximum(o, c) + rng.uniform(0, 6, len(c)),
                        "low": np.minimum(o, c) - rng.uniform(0, 6, len(c)), "close": c, "volume": 1.0}, index=idx15)
    h1 = m15.resample("1h").agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"})
    full = sr.signals(m15, h1, use_bias=True)
    cut = idx15[1000]
    part = sr.signals(m15[m15.index < cut], h1[h1.index + pd.Timedelta(hours=1) <= cut], use_bias=True)
    full_before = full[full.index <= cut - pd.Timedelta(minutes=15)]
    part = part[part.index <= cut - pd.Timedelta(minutes=15)]
    assert len(full_before) > 5
    pd.testing.assert_frame_equal(full_before, part)


def test_limit_entry_needs_trade_through_and_fill_order():
    # Short limit at 105 (upper wall) and long limit at 95 (lower wall), both live from bar 0.
    b = bars([(100, 101, 99, 100), (100, 105, 99, 104), (104, 105.5, 103, 103), (103, 103, 94, 94.5), (94.5, 95, 90, 91)])
    s = pd.DataFrame([{"direction": -1, "entry": "limit", "entry_level": 105, "stop": 108, "target": 94, "valid_bars": 10},
                      {"direction": 1, "entry": "limit", "entry_level": 95, "stop": 92, "target": 110, "valid_bars": 10}],
                     index=[pd.Timestamp("2025-06-10 14:00", tz="UTC")] * 2)
    t = simulate(b, s, COST)
    # bar1 only touches 105 (no fill); bar2 trades through -> short fills at 105; target 94 hit (trade-through) on bar4
    # the long at 95 would fill on bar3 while the short is open -> skipped (one position at a time)
    assert len(t) == 1 and t.direction.iloc[0] == -1 and t.entry_time.iloc[0] == b.index[2]
    assert t.exit_reason.iloc[0] == "target" and t.exit_time.iloc[0] == b.index[4]


def test_iv_walls_no_lookahead_and_calibration_shape():
    from propfarm.strategies import iv_walls as iv
    rng = np.random.default_rng(5)
    days = pd.date_range("2025-01-02", periods=120, freq="B")
    c = 20000 * np.exp(np.cumsum(rng.normal(0, 0.012, len(days))))
    d1 = pd.DataFrame({"open": c, "high": c * 1.01, "low": c * 0.99, "close": c, "volume": 1.0},
                      index=days.tz_localize("UTC"))
    w_full = iv.walls(d1, 1.645, 20)
    w_cut = iv.walls(d1.iloc[:80], 1.645, 20)
    pd.testing.assert_frame_equal(w_full.loc[w_cut.index], w_cut)
    assert (w_full.upper > w_full.anchor).all() and (w_full.lower < w_full.anchor).all()

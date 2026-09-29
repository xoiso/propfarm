"""screen1500 grammar: calendar features, pair rules, fast per-session path == engine, no lookahead."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

from propfarm.engine.fast import simulate_fast
from propfarm.lab.audit import audit, cutoffs
from propfarm.lab.registry import Context
from propfarm.strategies import wide as W

_spec = importlib.util.spec_from_file_location("screen1500", Path(__file__).resolve().parents[1] / "scripts" / "screen1500.py")
S = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(S)


def test_grammar_is_fixed_and_well_formed():
    r = W.generate()
    assert len(r) == 1500 and [x["id"] for x in r] == list(range(1500)) and r == W.generate()
    keys = {(tuple(x["conds"]), x["window"], x["dir"]) for x in r}
    assert len(keys) == 1500
    for x in r:
        assert x["window"] in W._valid_windows(x["conds"])
        if len(x["conds"]) == 2:
            a, b = x["conds"]
            assert W.COND[a][0] != W.COND[b][0] and W.FREQ[a] * W.FREQ[b] >= W.PAIR_MIN_JOINT
    assert all(W._SM[W.WINDOWS[x["window"]][0]] >= 930 for x in r if "on_up" in x["conds"])


def test_calendar_features():
    D = pd.DatetimeIndex(["2024-01-11", "2024-01-25", "2024-01-18", "2024-06-17", "2024-06-21", "2024-06-24",
                          "2024-07-01", "2024-07-03", "2024-07-05", "2024-05-24", "2024-03-11", "2024-11-04",
                          "2024-09-13", "2024-06-11", "2024-06-12"])
    f = W.calendar_features(D)
    on = lambda k: [str(d.date()) for d, v in zip(D, f[k]) if v]
    new = pd.DatetimeIndex(["2024-01-11", "2024-02-09", "2024-03-10", "2024-04-08", "2024-05-08", "2024-06-06",
                            "2024-07-05", "2024-08-04", "2024-09-03", "2024-10-02", "2024-11-01", "2024-12-01"])
    full = pd.DatetimeIndex(["2024-01-25", "2024-02-24", "2024-03-25", "2024-04-23", "2024-05-23", "2024-06-22",
                             "2024-07-21", "2024-08-19", "2024-09-18", "2024-10-17", "2024-11-15", "2024-12-15"])
    fn, ff = W.calendar_features(new), W.calendar_features(full)
    q = W.calendar_features(new + pd.Timedelta(days=7))                       # quarter moons: neither
    assert fn["new_moon"].all() and ff["full_moon"].all() and not (q["new_moon"] | q["full_moon"]).any()
    assert on("opex_fri") == ["2024-06-21"]
    assert set(on("opex_week")) == {"2024-01-18", "2024-06-17", "2024-06-21", "2024-03-11"}   # Mar 15 = 3rd Friday
    assert set(on("post_opex_week")) == {"2024-01-25", "2024-06-24", "2024-05-24"}
    assert set(on("pre_holiday")) == {"2024-07-03", "2024-05-24"} and on("post_holiday") == ["2024-07-05"]
    assert set(on("dst_monday")) == {"2024-03-11", "2024-11-04"} and on("friday_13") == ["2024-09-13"]
    assert set(on("tom_first3")) == {"2024-07-01", "2024-07-03", "2024-11-04"} and on("pre_fomc") == ["2024-06-11"]
    assert on("fomc_day") == ["2024-06-12"] and set(on("cpi_day")) == {"2024-01-11", "2024-06-12"}
    assert on("qtr_end_week") == ["2024-06-24"]                                  # last 5 NYSE days of June


def _env(seed=5):
    return S._market_env(*S._synthetic(320, seed), "MNQ")


def test_fast_path_equals_engine_trade_for_trade():
    e = _env()
    rng = np.random.default_rng(0)
    rules = [W.generate()[i] for i in rng.choice(1500, 80, replace=False)]
    for r in rules:
        pos, gross, net = S._rule_pnl(e, r, "2000-01-01", "2100-01-01")
        t = simulate_fast(e["mkt"], W.signals(e["days"], e["d1"], e["ext"], r), e["em"])
        assert len(t) == len(pos), r
        assert np.allclose(t["net_pnl"].to_numpy(), net) and np.allclose(t["gross_pnl"].to_numpy(), gross), r


def test_sample_has_no_lookahead():
    ctx = Context(*S._synthetic(260, 9))
    rules = W.generate()
    fam = S._family(rules)
    rng = np.random.default_rng(1)
    cases = [(fam, {"rule_id": int(i)}) for i in rng.choice(1500, 40, replace=False)]
    assert audit(cases, ctx, cutoffs(ctx, n_random=5, seed=9)) == []


def test_real_returns_undo_back_adjustment():
    d = pd.DataFrame({"close": [5000.0, 5010.0, 4990.0], "adj": [3000.0, 3000.0, 3000.0]})
    lr = W._real_lr(d)
    assert np.isclose(lr.iloc[1], np.log1p(10 / 2000)) and np.isclose(lr.iloc[2], np.log1p(-20 / 2010))
    assert np.isclose(W._real_lr(d.drop(columns="adj")).iloc[1], np.log1p(10 / 5000))


def test_nan_aware_rank_and_scheduled_holidays():
    s = pd.Series([np.nan] * 5 + list(range(10)), dtype=float)
    r = W._prank(s, n=252, minp=3)
    assert np.isnan(r.iloc[7]) and r.iloc[8] == 1.0 and r.iloc[-1] == 1.0     # NaNs never counted
    f = W.calendar_features(pd.DatetimeIndex(["2012-10-26", "2012-10-31"]))
    assert not f["pre_holiday"][0] and not f["post_holiday"][1]                  # Sandy was not scheduled

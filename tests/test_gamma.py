"""Batch 10 gamma_momentum: trades only after negative-gamma days, with the day's move, 15:30 -> 16:00; no lookahead."""
import numpy as np
import pandas as pd
import pytest

from propfarm.data import pipeline
from propfarm.lab.audit import audit, cutoffs
from propfarm.lab.registry import FAMILIES, Context
from propfarm.strategies.rebalance import nyse_open
from tests.synth import make, make_ext


def _ctx(days=200, seed=4):
    m1, d1 = make(days=days, seed=seed)
    return Context(m1, d1, make_ext(d1, ["GEX"], seed=seed))


def test_trades_follow_the_move_after_negative_gamma_only():
    ctx = _ctx()
    fam = FAMILIES["gamma_momentum"]
    s = fam.signals(ctx, {"gamma": "neg", "thr": 0.0, "entry": "15:30"})
    et = pd.DatetimeIndex(s.index).tz_convert("America/New_York")
    assert len(s) > 20 and ((et.hour == 15) & (et.minute == 30)).all()
    assert (pd.DatetimeIndex(s["exit_time"]).tz_convert("America/New_York").hour == 16).all()
    g = ctx.ext["GEX"]["close"]
    g.index = g.index.tz_localize(None)
    for t in s.index:                                           # latest GEX dated BEFORE the session was negative
        D = pd.Timestamp(t).tz_convert("America/New_York").tz_localize(None).normalize()
        assert g[g.index < D].iloc[-1] < 0
    days = ctx.days
    r = days.close_before("15:30")
    D = pd.DatetimeIndex(days.days)
    for t, row in s.iterrows():                                 # direction = sign of the move into 15:30
        i = D.get_loc(pd.Timestamp(t).tz_convert("America/New_York").tz_localize(None).normalize())
        j = i - 1
        while not nyse_open(D[j:j + 1])[0]:                    # previous NYSE session (CME-only days skipped)
            j -= 1
        assert np.sign(r[i] - days.close_before("16:00")[j]) == row["direction"]
    every = fam.signals(ctx, {"gamma": "any", "thr": 0.0, "entry": "15:30"})
    assert len(every) > 1.5 * len(s)


def test_gamma_rows_on_or_after_the_session_never_matter():
    ctx = _ctx(days=150, seed=6)
    fam = FAMILIES["gamma_momentum"]
    rng = np.random.default_rng(1)
    for p in ({"gamma": "neg", "thr": 0.0, "entry": "15:30"}, {"gamma": "low20", "thr": 0.0, "entry": "15:45"}):
        full = fam.signals(ctx, p)
        for t in full.index[::3]:
            D = pd.Timestamp(t).tz_convert("America/New_York").tz_localize(None).normalize()
            gx = ctx.ext["GEX"].copy()
            fut = gx.index.tz_localize(None) >= D
            gx.loc[fut, "close"] = rng.normal(0, 3000, fut.sum())       # random SIGNS from the session date on
            s = fam.signals(Context(ctx.m1, ctx.d1, {"GEX": gx}), p)
            assert t in s.index and s.loc[t, "direction"] == full.loc[t, "direction"]


def test_family_meta_and_audit():
    f = FAMILIES["gamma_momentum"]
    assert f.ext == ("GEX",) and set(f.nulls) == {"day_shuffle", "random_direction"} and len(f.variants()) == 8
    ctx = _ctx(days=220, seed=8)
    cases = [(f, p) for p in f.variants()] + [(f, {**f.variants()[0], **ov}) for ov in f.ablations.values()]
    assert audit(cases, ctx, cutoffs(ctx, n_random=6, seed=8)) == []


def test_gex_ingest(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline.store, "write", lambda df, sym, tf: tmp_path / "x")
    monkeypatch.setattr(pipeline.store, "write_meta", lambda meta, sym: tmp_path / "m")
    d = pd.DataFrame({"Date": pd.bdate_range("2011-05-02", periods=1500).strftime("%Y-%m-%d"),
                      "price": 1300.0, "dix": 0.4, "gex": np.sin(np.arange(1500) / 30) * 1e6})
    msg = pipeline.ingest_gex(d, "test")
    assert "1500 days" in msg and "2011-05-02" in msg
    with pytest.raises(ValueError):
        pipeline.ingest_gex(d.drop(columns="gex"), "test")

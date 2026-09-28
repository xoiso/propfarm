"""Batch 8 month_end_rebalance: calendar window, 60/40 deviation, direction, and no lookahead through Context.ext."""
import numpy as np
import pandas as pd
import pytest

from propfarm.lab import pipeline
from propfarm.lab.audit import audit, cutoffs
from propfarm.lab.registry import FAMILIES, Context, Family
from propfarm.strategies import rebalance as RB
from propfarm.strategies.common import frame
from tests.synth import make, make_ext


def _daily(values, dates):
    return pd.DataFrame({"open": values, "high": values, "low": values, "close": values, "volume": 1.0},
                        index=pd.DatetimeIndex(dates).tz_localize("UTC"))


def test_nyse_calendar_and_days_left():
    closed = ["2010-12-24", "2011-12-26", "2012-01-02", "2012-10-29", "2012-10-30", "2014-09-01", "2015-07-03",
              "2018-12-05", "2019-05-27", "2020-07-03", "2021-12-24", "2022-06-20", "2023-11-23", "2024-03-29",
              "2025-01-09"]
    open_ = ["2010-12-31", "2021-12-31", "2011-10-10", "2022-11-11", "2021-06-18", "2024-06-18"]
    assert not RB.nyse_open(pd.DatetimeIndex(closed)).any() and RB.nyse_open(pd.DatetimeIndex(open_)).all()
    d = pd.DatetimeIndex(["2024-05-27", "2024-05-28", "2024-05-31", "2024-06-27", "2024-06-28", "2024-06-03"])
    assert list(RB.nyse_days_left(d)) == [4, 4, 1, 2, 1, 19]       # Memorial Day and Juneteenth are not counted


def test_mix_deviation_matches_hand_calculation():
    dates = pd.bdate_range("2024-01-02", "2024-02-29")
    eq = pd.Series(100.0, index=dates)
    eq[dates >= "2024-02-15"] = 110.0                      # stocks +10% in February, bonds flat
    bd = pd.Series(50.0, index=dates)
    dev = RB.mix_deviation(eq, bd)
    assert dev["2024-02-14"] == pytest.approx(0.0)
    assert dev["2024-02-15"] == pytest.approx(0.6 * 1.1 / (0.6 * 1.1 + 0.4) - 0.6)
    assert dev[dates < "2024-02-01"].isna().all()           # January has no previous month-end in the data


def test_direction_is_against_the_month_and_reversal_day_is_with_it():
    m1, d1 = make(days=130, seed=3)
    dates = pd.bdate_range("2020-11-01", "2021-08-31")
    eq = _daily(100 * 1.01 ** np.arange(len(dates)), dates)  # stocks beat bonds every day -> mix overweight stocks
    bd = _daily(np.full(len(dates), 100.0), dates)
    ctx = Context(m1, d1, {"SPY": eq, "IEF": bd})
    fam = FAMILIES["month_end_rebalance"]
    s = fam.signals(ctx, {"window": 5, "min_dev": 0.0, "reversal": "yes"})
    et = pd.DatetimeIndex(s.index).tz_convert("America/New_York")
    assert ((et.hour == 18) & (et.minute == 0)).all() and s["exit_time"].isna().all()
    session = (et + pd.Timedelta(hours=6)).normalize().tz_localize(None)   # 18:00 ET opens the NEXT day's session
    assert RB.nyse_open(session).all()                        # CME holiday sessions (no cash close) are skipped
    left = RB.nyse_days_left(session)
    assert (s["direction"][left <= 5] == -1).all()           # overweight stocks -> funds sell -> we are short
    rev = s[left > 5]
    assert len(rev) > 0 and (rev["direction"] == 1).all()    # first session of the new month: the unwind, long
    assert (session[left > 5].day <= 4).all()
    assert len(fam.signals(ctx, {"window": 5, "min_dev": 0.5, "reversal": "yes"})) == 0   # threshold filters
    assert (fam.signals(ctx, {"window": 3, "min_dev": 0.0, "reversal": "no", "sig": "none"})["direction"] == 1).all()


def test_stale_or_gappy_external_data_never_trades():
    m1, d1 = make(days=130, seed=3)
    dates = pd.bdate_range("2020-11-01", "2021-08-31")
    eq = _daily(100 * 1.01 ** np.arange(len(dates)), dates)
    bd = _daily(np.full(len(dates), 100.0), dates)
    fam, p = FAMILIES["month_end_rebalance"], {"window": 5, "min_dev": 0.0, "reversal": "yes"}
    sess = lambda s: (pd.DatetimeIndex(s.index).tz_convert("America/New_York") + pd.Timedelta(hours=6)).normalize().tz_localize(None)
    stale = fam.signals(Context(m1, d1, {"SPY": eq[eq.index < "2021-03-10"], "IEF": bd[bd.index < "2021-03-10"]}), p)
    assert len(stale) and sess(stale).max() < pd.Timestamp("2021-03-18")      # nothing after the data ends
    gap = (eq.index < "2021-04-01") | (eq.index >= "2021-05-01")               # April missing entirely
    g = sess(fam.signals(Context(m1, d1, {"SPY": eq[gap], "IEF": bd[gap]}), p))
    assert pd.Timestamp("2021-04-01") in g                                     # reversal on March's (known) close
    assert not ((g >= "2021-04-02") & (g < "2021-06-01")).any()                # April: stale; May: no anchor
    assert (g >= "2021-06-01").any()                                           # back once a valid anchor exists


def test_every_session_signal_ignores_closes_dated_on_or_after_it():
    """Direct per-session check (pre-freeze review): randomize every external row dated >= D -> D's trade is the
    same. Stronger than the sampled audit for a sparse, sign-only family."""
    m1, d1 = make(days=150, seed=6)
    ext = make_ext(d1, ["SPY", "IEF"], seed=6)
    fam = FAMILIES["month_end_rebalance"]
    rng = np.random.default_rng(0)
    for p in ({"window": 5, "min_dev": 0.0, "reversal": "yes"}, {"window": 23, "min_dev": 0.0, "reversal": "yes"}):
        full = fam.signals(Context(m1, d1, ext), p)
        et = pd.DatetimeIndex(full.index).tz_convert("America/New_York")
        for t, D in zip(full.index, (et + pd.Timedelta(hours=6)).normalize().tz_localize(None)):
            pz = {}
            for n, df in ext.items():
                df = df.copy()
                fut = df.index.tz_localize(None) >= D
                df.loc[fut, "close"] = df.loc[fut, "close"].to_numpy() * np.exp(rng.normal(0, 0.05, fut.sum()))
                pz[n] = df
            s = fam.signals(Context(m1, d1, pz), p)
            assert t in s.index and s.loc[t, "direction"] == full.loc[t, "direction"], (p, D)


def test_no_lookahead_through_external_series_and_leak_is_caught():
    m1, d1 = make(days=200, seed=4)
    ctx = Context(m1, d1, make_ext(d1, ["IEF", "SPY"], seed=4))
    fam = FAMILIES["month_end_rebalance"]
    cases = [(fam, p) for p in fam.variants()] + [(fam, {**fam.variants()[0], **ov}) for ov in fam.ablations.values()]
    cuts = cutoffs(ctx, n_random=6, seed=4)
    assert audit(cases, ctx, cuts) == []

    def leaky(c, p):     # uses the session date's OWN close (not yet known at the 18:00 open): must be caught
        D = pd.DatetimeIndex(c.days.days)
        spy = c.ext["SPY"]["close"]
        spy = pd.Series(spy.to_numpy(), index=spy.index.tz_localize(None))
        r = spy.pct_change().reindex(D).to_numpy()
        t = c.days.ts("18:00")
        return frame([{"time": t[i], "direction": 1 if r[i] > 0 else -1, "entry": "market", "stop": -1e9 * (1 if r[i] > 0 else -1),
                       "target": 1e9 * (1 if r[i] > 0 else -1), "exit_time": pd.NaT}
                      for i in range(len(D)) if np.isfinite(r[i]) and not pd.isna(t[i])])
    bad = Family("leaky_ext", 1, "test", {"x": [0]}, leaky, ext=("SPY",))
    assert audit([(bad, {"x": 0})], ctx, cuts)


def test_family_declares_ext_and_day_hold_nulls():
    f = FAMILIES["month_end_rebalance"]
    assert f.ext == ("SPY", "IEF") and set(f.nulls) == {"day_shuffle", "random_direction"} and not f.retired
    assert FAMILIES["panic_reversal"].retired
    g = Family(f.name, f.version, f.hypothesis, f.grid, f.fn, f.ablations, deps=f.deps, nulls=f.nulls)
    assert g.spec_hash() != f.spec_hash()                  # the external series are part of the frozen spec


def test_evaluate_refuses_without_the_external_series(tmp_path):
    m1, d1 = make(days=60, seed=1)
    dirs = {"ledger_root": tmp_path / "ledger", "prereg_root": tmp_path / "prereg", "runs_root": tmp_path / "runs"}
    with pytest.raises(ValueError, match="SPY"):
        pipeline.evaluate(FAMILIES["month_end_rebalance"], m1, d1, vault_start="2099-01-01",
                          progress=lambda *a: None, **dirs)

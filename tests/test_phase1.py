"""Phase 1 tests on synthetic Databento-shaped data (real vendors are unreachable from CI/sandbox)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from propfarm.costs import FuturesCost, CryptoCost, load_cost
from propfarm.data import store
from propfarm.data.continuous import build_continuous
from propfarm.data.resample import resample
from propfarm.data.sessions import add_session_markers
from propfarm.data.validate import validate, _futures_open, DataValidationError, validate_or_raise
from propfarm.data import pipeline, sources

CARRY = 50.0


def synth_contracts(start="2025-06-01", end="2025-10-01", roll="2025-09-12", seed=0) -> pd.DataFrame:
    """Two MNQ contracts (U5, Z5) + a calendar spread row. Z trades CARRY points above U."""
    rng = np.random.default_rng(seed)
    idx = pd.date_range(start, end, freq="1min", tz="UTC", inclusive="left")
    idx = idx[_futures_open(idx)]
    fv = 20000 + np.cumsum(rng.normal(0, 2.0, len(idx)))
    fv = np.round(fv / 0.25) * 0.25
    frames = []
    before = idx < pd.Timestamp(roll, tz="UTC")
    for sym, off, vol_hi in (("MNQU5", 0.0, before), ("MNQZ5", CARRY, ~before)):
        c = fv + off
        o = np.r_[c[0], c[:-1]]
        hi = np.maximum(o, c) + 0.5
        lo = np.minimum(o, c) - 0.5
        v = np.where(vol_hi, 1000, 50).astype(float)
        frames.append(pd.DataFrame({"symbol": sym, "open": o, "high": hi, "low": lo, "close": c, "volume": v}, index=idx))
    spread = pd.DataFrame({"symbol": "MNQU5-MNQZ5", "open": -CARRY, "high": -CARRY, "low": -CARRY, "close": -CARRY,
                           "volume": 5.0}, index=idx[:100])
    df = pd.concat(frames + [spread]).sort_index()
    df.index.name = "ts"
    return df


@pytest.fixture(scope="module")
def raw():
    return synth_contracts()


def test_continuous_single_roll_and_no_jump(raw):
    cont = build_continuous(raw, "MNQ")
    rolls = cont.attrs["rolls"]
    assert len(rolls) == 1
    d, old, new, adj = rolls[0]
    assert (old, new) == ("MNQU5", "MNQZ5") and adj == pytest.approx(CARRY)
    # Latest segment is raw Z prices; history shifted up by CARRY -> seamless series.
    z = raw[raw.symbol == "MNQZ5"]["close"]
    tail = cont[cont.contract == "MNQZ5"]
    assert np.allclose(tail["close"], z.loc[tail.index])
    head = cont[cont.contract == "MNQU5"]
    u = raw[raw.symbol == "MNQU5"]["close"]
    assert np.allclose(head["close"], u.loc[head.index] + CARRY)
    r = validate(cont, "MNQ")
    assert r.ok, r
    assert r.stats["rolls"] == 1 and r.stats["max_roll_z"] < 10


def test_roll_decided_without_lookahead(raw):
    cont = build_continuous(raw, "MNQ")
    first_z = cont.index[cont.contract == "MNQZ5"][0]
    # Volume flips on 2025-09-12 (UTC midnight falls in trading day 09-12); switch must be the NEXT trading day.
    assert first_z > pd.Timestamp("2025-09-12", tz="UTC")


def test_validator_catches_unadjusted_roll(raw):
    naive = pd.concat([raw[(raw.symbol == "MNQU5") & (raw.index < "2025-09-13")],
                       raw[(raw.symbol == "MNQZ5") & (raw.index >= "2025-09-13")]]).sort_index()
    naive = naive.rename(columns={"symbol": "contract"})
    naive["roll"] = naive.contract != naive.contract.shift()
    naive.iloc[0, naive.columns.get_loc("roll")] = False
    r = validate(naive, "MNQ-naive")
    assert not r.ok and any("unadjusted" in h for h in r.hard)


def test_validator_hard_failures(raw):
    cont = build_continuous(raw, "MNQ")
    bad = cont.copy()
    for i in range(0, 60000, 6000):  # 10 isolated spikes
        bad.iloc[i + 100, bad.columns.get_loc("close")] *= 1.05
        bad.iloc[i + 100, bad.columns.get_loc("high")] = bad.iloc[i + 100]["close"]
    assert any("bad prints" in h for h in validate(bad, "x").hard)
    dup = pd.concat([cont.iloc[:10], cont])
    assert any("duplicate" in h for h in validate(dup.sort_index(), "x").hard)
    hl = cont.copy()
    hl.iloc[5, hl.columns.get_loc("high")] = hl.iloc[5]["low"] - 1
    assert any("high/low" in h for h in validate(hl, "x").hard)
    thin = cont.iloc[::3]
    assert any("coverage" in h for h in validate(thin, "x").hard)
    with pytest.raises(DataValidationError):
        validate_or_raise(thin, "x")


def test_resample_labels_and_values(raw):
    cont = build_continuous(raw, "MNQ")
    five = resample(cont, "5m")
    b = five.index[10]
    win = cont.loc[b: b + pd.Timedelta(minutes=4)]
    assert five.loc[b, "open"] == win["open"].iloc[0] and five.loc[b, "close"] == win["close"].iloc[-1]
    assert five.loc[b, "high"] == win["high"].max() and five.loc[b, "volume"] == win["volume"].sum()
    daily = resample(cont, "1d")
    # Sunday 18:00 ET (Globex open) is the first bar of Monday's trading day; Monday 16:59 ET is its last.
    sun = pd.Timestamp("2025-06-08 18:00", tz="America/New_York").tz_convert("UTC")
    end = pd.Timestamp("2025-06-09 16:59", tz="America/New_York").tz_convert("UTC")
    mon = pd.Timestamp("2025-06-09", tz="UTC")
    assert daily.loc[mon, "open"] == cont.loc[sun, "open"] and daily.loc[mon, "close"] == cont.loc[end, "close"]


def test_sessions():
    ts = pd.DatetimeIndex([pd.Timestamp(f"2025-06-10 {h}", tz="America/New_York") for h in ("19:00", "04:00", "10:00", "08:30")]).tz_convert("UTC")
    m = add_session_markers(pd.DataFrame({"close": 1.0}, index=ts))
    assert list(m.session) == ["asia", "london", "ny", "ny"]
    assert list(m.rth) == [False, False, True, False]


def test_futures_cost_math():
    c = load_cost("MNQ")
    assert c.per_side == pytest.approx(0.85 + 0.5 * 0.5) and c.round_turn == pytest.approx(2.2)
    t = pd.DataFrame({"entry_price": [20000.0, 20000.0], "exit_price": [20010.0, 19990.0], "direction": [1, -1], "qty": [1, 2]})
    out = c.apply(t)
    assert out.gross_pnl.tolist() == [20.0, 40.0]
    assert out.net_pnl.iloc[0] == pytest.approx(20.0 - 2.2)
    assert out.net_pnl.iloc[1] == pytest.approx(40.0 - 4.4)
    nq = load_cost("NQ")
    assert nq.point_value == 20.0


def test_crypto_cost_with_funding():
    c = CryptoCost("BTC/USDT", fee_bps=5, slippage_bps=0)
    t0, t1 = pd.Timestamp("2025-01-01", tz="UTC"), pd.Timestamp("2025-01-02", tz="UTC")
    t = pd.DataFrame({"entry_price": [100.0], "exit_price": [110.0], "direction": [1], "qty": [1.0],
                      "entry_time": [t0], "exit_time": [t1]})
    f = pd.Series([0.001, 0.001, 0.001], index=pd.date_range(t0 + pd.Timedelta(hours=8), periods=3, freq="8h"))
    out = c.apply(t, f)
    assert out.funding.iloc[0] == pytest.approx(0.3)
    assert out.net_pnl.iloc[0] == pytest.approx(10 - (210 * 5e-4) - 0.3)


def test_csv_import(tmp_path):
    p = tmp_path / "tv.csv"
    pd.DataFrame({"time": [1717000000, 1717000060], "open": [1, 2], "high": [2, 3], "low": [0.5, 1.5], "close": [1.5, 2.5]}).to_csv(p, index=False)
    df = sources.csv_file(str(p))
    assert df.index.tz is not None and list(df.columns) == ["open", "high", "low", "close", "volume"]


def test_end_to_end_gate(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(store, "ROOT", tmp_path)
    raw = synth_contracts("2025-01-05", "2026-02-01", roll="2025-09-12", seed=1)
    cont = build_continuous(raw, "MNQ")
    pipeline.ingest(cont, "MNQ", "futures")
    assert ("MNQ", "5m") in store.available() and ("MNQ", "1d") in store.available()
    import main
    t = main.phase1_gate("MNQ")
    out = capsys.readouterr().out
    assert "PHASE 1 GATE: PASS" in out
    assert (t.gross_pnl - t.net_pnl).round(6).eq(2.2).all()


def test_gate_counts_full_year_inclusive(tmp_path, monkeypatch, capsys):
    """Exactly one year of data requested with an exclusive end (e.g. 2025-09-01 -> 2026-09-01) must pass."""
    monkeypatch.setattr(store, "ROOT", tmp_path)
    raw = synth_contracts("2025-09-01", "2026-09-01", roll="2026-03-12", seed=2)
    pipeline.ingest(build_continuous(raw, "MNQ"), "MNQ", "futures")
    import main
    main.phase1_gate("MNQ")
    assert "PHASE 1 GATE: PASS" in capsys.readouterr().out


def test_key_lookup_prefers_env(monkeypatch):
    # stub the registry so the operator's real key is never read (or printed on failure)
    monkeypatch.setattr(sources, "_windows_user_env", lambda name: "db-registry")
    monkeypatch.setenv("DATABENTO_API_KEY", "db-test")
    assert sources.databento_key() == "db-test"
    monkeypatch.delenv("DATABENTO_API_KEY")
    assert sources.databento_key() == "db-registry"
    monkeypatch.setattr(sources, "_windows_user_env", lambda name: None)
    assert sources.databento_key() is None


def test_new_download_merges_with_existing_history(tmp_path, monkeypatch):
    """A second paid download must extend history, never replace it; rolls are rebuilt across the join."""
    monkeypatch.setattr(store, "ROOT", tmp_path / "parquet")
    raw_root = tmp_path / "raw"
    full = synth_contracts("2025-06-01", "2025-11-01", roll="2025-09-12", seed=4)
    later = full[full.index >= "2025-09-01"]           # "first" download (like our 2025-09.. file)
    earlier = full[full.index < "2025-09-01"]          # "second" download of older history
    (raw_root).mkdir()
    later.to_parquet(raw_root / "MNQ_contracts_1m.parquet")
    monkeypatch.setattr(sources, "databento_futures", lambda *a, **k: earlier)
    pipeline.futures_databento("MNQ", "2025-06-01", "2025-09-01", approve=lambda c: True, root=raw_root)
    assert (raw_root / "MNQ" / "2025-06-01_2025-09-01.parquet").exists()      # paid chunk kept
    got = store.read("MNQ", "1m")
    want = build_continuous(full, "MNQ")
    assert got.index.min() == want.index.min() and got.index.max() == want.index.max()
    assert np.allclose(got["close"].to_numpy(), want["close"].to_numpy())


def test_failed_validation_keeps_paid_chunk_and_old_store(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "ROOT", tmp_path / "parquet")
    raw_root = tmp_path / "raw"
    good = synth_contracts("2025-06-01", "2025-08-01", roll="2025-07-01", seed=5)
    pipeline.ingest(build_continuous(good, "MNQ"), "MNQ", "futures")
    before = store.read("MNQ", "1m")
    bad = good.iloc[::3]                                       # far too many missing bars -> validator fails
    monkeypatch.setattr(sources, "databento_futures", lambda *a, **k: bad)
    with pytest.raises(DataValidationError):
        pipeline.futures_databento("MNQ", "2025-06-01", "2025-08-01", approve=lambda c: True, root=raw_root)
    assert (raw_root / "MNQ" / "2025-06-01_2025-08-01.parquet").exists()
    pd.testing.assert_frame_equal(store.read("MNQ", "1m"), before)


def test_news_whipsaw_is_kept_but_disconnected_spike_is_flagged(raw):
    cont = build_continuous(raw, "MNQ")
    i = 20000
    real = cont.copy()      # real whipsaw: big up bar, next bar continues FROM it then drops back, heavy volume
    c0 = real["close"].iloc[i - 1]
    real.iloc[i, real.columns.get_indexer(["open", "high", "low", "close", "volume"])] = [c0, c0 + 60, c0, c0 + 60, 5000]
    real.iloc[i + 1, real.columns.get_indexer(["open", "high", "low", "close", "volume"])] = [c0 + 60, c0 + 60, c0, c0, 5000]
    r = validate(real, "whipsaw")
    assert r.stats["bad_prints"] == 0 and r.stats["news_whipsaws_kept"] >= 1
    bad = cont.copy()       # bad print: lone spike, next bar opens back at the old price
    bad.iloc[i, bad.columns.get_indexer(["high", "close"])] = [c0 + 60, c0 + 60]
    assert validate(bad, "bad").stats["bad_prints"] >= 1


def test_roll_on_weekend_open_judged_against_weekend_gaps():
    """A roll landing on Sunday's open after a real weekend gap must not be mistaken for a missing adjustment."""
    full = synth_contracts("2025-06-01", "2025-10-01", roll="2025-09-11 22:00", seed=6)  # volume flips for Friday -> switch at Sunday open
    cont = build_continuous(full, "MNQ")
    k = np.flatnonzero(cont["roll"].to_numpy())[0]
    assert cont.index[k].tz_convert("America/New_York").day_name() == "Sunday"
    # real markets gap at every session open (overnight/weekend news); give the synthetic data such gaps
    rng = np.random.default_rng(1)
    opens = np.flatnonzero((pd.Series(cont.index).diff() > pd.Timedelta(minutes=30)).to_numpy())
    shift = np.zeros(len(cont))
    for j in opens:
        shift[j:] += rng.normal(0, 30)
    shift[k:] += 45.0                                            # a genuine 45-point weekend gap at the roll
    for col in ("open", "high", "low", "close"):
        cont[col] = cont[col] + shift
    assert validate(cont, "weekend-roll").ok


def test_big_real_weekend_gap_at_a_roll_is_not_called_unadjusted():
    """NQ 2011-2017 case: weekday reopens gap little, weekends gap a lot (news). A large but genuine weekend gap at
    a Sunday-open roll must be judged against other WEEKEND gaps, not against the small weekday reopens."""
    full = synth_contracts("2025-01-05", "2025-10-01", roll="2025-09-11 22:00", seed=7)
    cont = build_continuous(full, "MNQ")
    k = np.flatnonzero(cont["roll"].to_numpy())[0]
    rng = np.random.default_rng(2)
    gaps = pd.Series(cont.index).diff()
    shift = np.zeros(len(cont))
    for j in np.flatnonzero((gaps > pd.Timedelta(minutes=30)).to_numpy()):
        shift[j:] += rng.normal(0, 60 if gaps.iloc[j] > pd.Timedelta(hours=24) else 5)   # weekends move much more
    shift[k:] += 180.0                                     # a genuine ~0.9% weekend news gap at the roll
    for col in ("open", "high", "low", "close"):
        cont[col] = cont[col] + shift
    r = validate(cont, "weekend-news-roll")
    assert r.ok, r


def test_exact_roll_check_matches_new_contract_and_catches_missing_adjustment(raw):
    from propfarm.data.continuous import roll_residuals
    cont = build_continuous(raw, "MNQ")
    assert cont.attrs["roll_resid"] and all(abs(r) < 1e-9 for _, r in cont.attrs["roll_resid"])
    naive = cont.copy()
    for col in ("open", "high", "low", "close"):
        naive[col] = naive[col] - naive["adj"]                  # the stitching bug: no back-adjustment
    assert all(abs(r) == pytest.approx(CARRY) for _, r in roll_residuals(naive, raw))


def test_rebuild_refuses_a_badly_adjusted_series(tmp_path, monkeypatch):
    """If the builder's adjustment were wrong, rebuild must raise and store nothing."""
    from propfarm.data import continuous
    raw = synth_contracts("2025-06-01", "2025-10-01", roll="2025-09-12", seed=8)
    (tmp_path / "MNQ").mkdir()
    raw.to_parquet(tmp_path / "MNQ" / "chunk.parquet")
    real = continuous.build_continuous

    def broken(r, root):
        out = real(r, root)
        out.attrs["roll_resid"] = [(out.index[1], 50.0)]
        return out
    monkeypatch.setattr(pipeline, "build_continuous", broken)
    monkeypatch.setattr(pipeline.store, "write", lambda *a, **k: (_ for _ in ()).throw(AssertionError("stored")))
    with pytest.raises(DataValidationError, match="back-adjustment off"):
        pipeline.rebuild("MNQ", tmp_path)


def test_splice_joins_older_history_onto_newer_price_scale(tmp_path, monkeypatch):
    """NQ (older) + MNQ (newer) -> one series: same-expiry join, older part shifted onto the newer adjusted scale,
    point moves unchanged everywhere, validated and stored under the new name. Costs alias to MNQ."""
    monkeypatch.setattr(store, "ROOT", tmp_path)
    big = synth_contracts("2025-06-01", "2025-10-01", roll="2025-09-12", seed=9)
    old = big[big.index < "2025-08-01"].copy()
    old["symbol"] = old["symbol"].str.replace("MNQ", "NQ", regex=False)
    new = big[big.index >= "2025-08-01"]
    co, cn = build_continuous(old, "NQ"), build_continuous(new, "MNQ")
    store.write(co, "NQ", "1m")
    store.write(cn, "MNQ", "1m")
    rep = pipeline.splice("MNQX", "NQ", "MNQ")
    out = store.read("MNQX", "1m")
    assert "[PASS]" in rep[0] and len(out) == len(co) + len(cn)
    assert np.allclose(out["close"].diff().loc[co.index[1:]], co["close"].diff().iloc[1:])      # moves unchanged
    assert np.allclose(out.loc[cn.index, "close"], cn["close"])                                  # newer part untouched
    j = out.index.get_loc(cn.index[0])
    assert abs(out["close"].iloc[j] - out["close"].iloc[j - 1]) < 20                             # seamless join
    from propfarm.lab.execution import ExecutionModel
    a, b = ExecutionModel.load("MNQX"), ExecutionModel.load("MNQ")
    assert (a.tick_value, a.commission_per_side, a.spread_rth) == (b.tick_value, b.commission_per_side, b.spread_rth)
    assert load_cost("MNQX").tick_value == load_cost("MNQ").tick_value


def test_splice_refuses_mismatched_expiries(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "ROOT", tmp_path)
    big = synth_contracts("2025-06-01", "2025-10-01", roll="2025-09-12", seed=10)
    old = big[big.index < "2025-09-20"].copy()                    # ends on Z5 ...
    old["symbol"] = old["symbol"].str.replace("MNQ", "NQ", regex=False)
    new = big[(big.index >= "2025-09-20") & (big.symbol == "MNQU5")]  # ... newer starts on U5
    store.write(build_continuous(old, "NQ"), "NQ", "1m")
    store.write(build_continuous(new, "MNQ"), "MNQ", "1m")
    with pytest.raises(DataValidationError, match="expiry"):
        pipeline.splice("MNQX", "NQ", "MNQ")


def test_single_digit_year_codes_are_resolved_per_decade():
    """ES 2010-2025: 'ESM0' is June 2010 AND June 2020. The builder must not stop at 2019 (the bug that truncated
    the first ES build) and must keep one-decade codes (all of NQ/MNQ) under their original names."""
    from propfarm.data.continuous import resolve_codes
    idx = pd.DatetimeIndex(["2010-06-07 14:00", "2010-06-08 14:00", "2020-06-01 14:00", "2020-06-02 14:00",
                            "2019-12-02 14:00", "2020-03-02 14:00"], tz="UTC")
    raw = pd.DataFrame({"symbol": ["ESM0", "ESM0", "ESM0", "ESM0", "ESH0", "ESH0"], "open": 1.0, "high": 1.0,
                        "low": 1.0, "close": 1.0, "volume": 1.0}, index=idx)
    out, key = resolve_codes(raw, "ES")
    assert list(out["symbol"]) == ["ESM10", "ESM10", "ESM20", "ESM20", "ESH0", "ESH0"]
    assert key == {"ESM10": (2010, 6), "ESM20": (2020, 6), "ESH0": (2020, 3)}
    from propfarm.data.continuous import outrights
    mnq, k2 = resolve_codes(outrights(synth_contracts(), "MNQ"), "MNQ")    # one decade: names untouched
    assert set(mnq["symbol"]) == {"MNQU5", "MNQZ5"} and k2 == {"MNQU5": (2025, 9), "MNQZ5": (2025, 12)}


def test_verified_roll_moves_pass_but_unverified_jumps_fail():
    """A crash-sized move on a roll bar (ES 2020-03-16) is kept when the builder proved the adjustment exact,
    and still blocks storage when nothing verified it."""
    from propfarm.data.validate import validate
    raw = synth_contracts("2025-01-05", "2025-12-01", roll="2025-09-12", seed=3)
    cont = build_continuous(raw, "MNQ")
    i = int(np.flatnonzero(cont["roll"].to_numpy())[0])
    jump = cont.copy()
    for c in ("open", "high", "low", "close"):
        jump.iloc[i:, jump.columns.get_loc(c)] += 3000.0            # huge move exactly on the roll bar
    t = jump.index[i]
    assert any("roll jumps look unadjusted" in h for h in validate(jump, "MNQ").hard)
    r = validate(jump, "MNQ", verified_rolls=[str(t)])
    assert not any("roll jumps" in h for h in r.hard) and any("verified exact" in s for s in r.soft)

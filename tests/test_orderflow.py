"""Order-flow download/aggregation and the credit-only money lock (Databento is faked: no network, no charges)."""
from __future__ import annotations

import builtins

import numpy as np
import pandas as pd
import pytest

import main
from propfarm import billing
from propfarm.data import orderflow, sources, store


def _fake_trades(start, end, seed=0):
    rng = np.random.default_rng(seed)
    idx = pd.date_range(start, end, freq="7s", tz="UTC", inclusive="left")[:4000]
    return pd.DataFrame({"symbol": rng.choice(["NQU5", "NQZ5", "NQU5-NQZ5"], len(idx), p=[.7, .25, .05]),
                         "price": 20000 + rng.normal(0, 5, len(idx)).round(2),
                         "size": rng.choice([1, 2, 5, 12], len(idx)).astype("int32"),
                         "side": rng.choice(["B", "A", "N"], len(idx), p=[.48, .48, .04])}, index=idx.rename("ts"))


def test_month_windows():
    assert orderflow.month_windows("2025-01-15", "2025-03-10") == [
        ("2025-01-15", "2025-02-01"), ("2025-02-01", "2025-03-01"), ("2025-03-01", "2025-03-10")]


def test_fetch_trades_saves_each_month_first_books_spend_and_never_pays_twice(tmp_path, monkeypatch):
    calls = {"cost": 0, "get": 0}
    monkeypatch.setattr(sources, "databento_cost", lambda *a, **k: (calls.__setitem__("cost", calls["cost"] + 1), 1.5)[1])
    monkeypatch.setattr(sources, "databento_trades", lambda p, a, b, d: (calls.__setitem__("get", calls["get"] + 1), _fake_trades(a, b))[1])
    spent = []
    rep = orderflow.fetch_trades("NQ", "2025-07-01", "2025-09-01", approve=lambda c: c == 3.0,
                                 record=lambda c, n: spent.append(c), root=tmp_path)
    assert calls["get"] == 2 and spent == [1.5, 1.5] and len(list((tmp_path / "NQ_trades").glob("*.parquet"))) == 2
    rep = orderflow.fetch_trades("NQ", "2025-07-01", "2025-09-01", approve=lambda c: True, root=tmp_path)
    assert calls["get"] == 2 and "nothing to download" in rep[0]           # already on disk: not requested again
    with pytest.raises(RuntimeError, match="not approved"):
        orderflow.fetch_trades("NQ", "2025-09-01", "2025-10-01", approve=lambda c: False, root=tmp_path)
    assert calls["get"] == 2


def test_flow_bars_count_aggressors():
    t = _fake_trades("2025-07-01", "2025-07-02")
    fb = orderflow.flow_bars(t, big=10)
    one = t[t.symbol == "NQU5"]
    assert fb.xs("NQU5", level="symbol")["buy_vol"].sum() == one.loc[one.side == "B", "size"].sum()
    assert fb.xs("NQU5", level="symbol")["big_sell_vol"].sum() == one.loc[(one.side == "A") & (one["size"] >= 10), "size"].sum()
    assert fb["n_trades"].sum() == len(t)


def test_build_flow_follows_the_front_contract(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "ROOT", tmp_path / "parquet")
    t = _fake_trades("2025-07-01", "2025-07-02")
    (tmp_path / "NQ_trades").mkdir(parents=True)
    t.to_parquet(tmp_path / "NQ_trades" / "2025-07-01_2025-07-02.parquet")
    mins = pd.date_range("2025-07-01", periods=400, freq="1min", tz="UTC")
    px = pd.DataFrame({"open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0, "volume": 1.0,
                       "contract": np.where(np.arange(400) < 200, "NQU5", "NQZ5")}, index=mins)
    store.write(px, "NQ", "1m")
    orderflow.build_flow("NQ", root=tmp_path)
    f = store.read("NQ_FLOW", "1m")
    m = mins[250]                                                            # front is NQZ5 here
    exp = t[(t.index.floor("1min") == m) & (t.symbol == "NQZ5")]
    if len(exp):
        assert f.loc[m, "buy_vol"] == exp.loc[exp.side == "B", "size"].sum()
        assert f.loc[m, "delta"] == f.loc[m, "buy_vol"] - f.loc[m, "sell_vol"]


def test_credit_lock_blocks_anything_that_could_reach_the_card(tmp_path, monkeypatch):
    monkeypatch.setattr(billing, "LEDGER", tmp_path / "ledger.csv")
    billing.set_credit(20.0)
    asked = []
    monkeypatch.setattr(builtins, "input", lambda *_: (asked.append(1), "yes")[1])
    assert main.credit_lock(16.0) is True            # 20 - 3 buffer = 17 available
    assert main.credit_lock(18.0) is False           # would dip into the buffer / card: blocked without asking
    assert asked == []
    assert main.credit_lock(18.0, allow_card=True) is True

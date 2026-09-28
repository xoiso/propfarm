"""Batch 6 breadth replication: ES/RTY research series and the frozen replication families."""
import pandas as pd

from propfarm.data import pipeline, store
from propfarm.lab.execution import ExecutionModel
from propfarm.lab.registry import FAMILIES
from tests.synth import make


def test_research_series_are_costed_as_the_micro():
    es, rty, nq = ExecutionModel.load("ESX"), ExecutionModel.load("RTYX"), ExecutionModel.load("MNQX")
    assert (es.tick_size, es.point_value) == (0.25, 5.0)        # MES: $5 per index point
    assert (rty.tick_size, rty.point_value) == (0.10, 5.0)      # M2K: $5 per index point
    assert nq.point_value == 2.0 and rty.spread_rth >= es.spread_rth


def test_replication_families_are_identical_copies_frozen_with_their_source():
    for n, orig in (("orb_x", "orb"), ("noise_area_x", "noise_area"), ("nr_breakout_x", "nr_breakout")):
        f, o = FAMILIES[n], FAMILIES[orig]
        assert f.grid == o.grid and f.ablations == o.ablations and o.retired   # batch 6 itself retired after its run
        assert f.deps and "REPLICATION" in f.hypothesis


def test_research_copy_stores_a_validated_copy(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "ROOT", tmp_path)
    m1, _ = make(days=30, seed=1)
    m1 = m1.assign(contract="ESZ5", adj=0.0, roll=False)
    store.write(m1, "ES", "1m")
    out = pipeline.research_copy("ESX", "ES")
    got = store.read("ESX", "1m")
    assert len(got) == len(m1) and (got["close"].to_numpy() == m1["close"].to_numpy()).all()
    assert any("copy of ES" in line for line in out)

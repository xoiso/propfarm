"""sigma_confluence: zone geometry, one OCO trade per day, ablations, and no lookahead."""
import numpy as np
import pandas as pd

from propfarm.lab.audit import audit_family, cutoffs
from propfarm.lab.registry import FAMILIES, Context
from propfarm.strategies import confluence as CF
from tests.synth import make


def _ctx(days=120, seed=3):
    m1, d1 = make(days=days, seed=seed)
    return Context(m1, d1)


def test_registered_with_ablations_and_grid():
    f = FAMILIES["sigma_confluence"]
    assert not f.retired and len(f.variants()) == 32
    assert set(f.ablations) == {"level_only", "band_only"}


def test_signals_geometry_and_one_oco_group_per_day_side():
    ctx = _ctx()
    for mode in ("fade", "follow"):
        s = CF.signals(ctx.days, z=1.0, tol=0.3, mode=mode, stop=0.25, target="1R")
        assert len(s) > 0, mode
        risk = (s["entry_level"] - s["stop"]) * s["direction"]
        assert (risk >= CF.MIN_RISK - 1e-9).all()
        assert ((s["target"] - s["entry_level"]) * s["direction"] > 0).all()
        assert set(s["entry"].unique()) == ({"limit"} if mode == "fade" else {"stop"})
        assert (s["valid_bars"] >= 1).all()
        # at most one order per (day, direction) in the confluence mode
        assert s.groupby(["oco", "direction"]).size().max() == 1


def test_fade_enters_toward_the_settle_side_of_the_zone_and_follow_beyond_it():
    ctx = _ctx()
    f = CF.signals(ctx.days, z=1.0, tol=0.3, mode="fade")
    o = CF.signals(ctx.days, z=1.0, tol=0.3, mode="follow")
    # fade shorts (d=-1) sit ABOVE the prior settle, longs below it
    settle = ctx.days.prev_settle.to_numpy()
    for s in (f, o):
        d = s["direction"].to_numpy()
        i = s["oco"].astype(int).to_numpy()
        zone_side = np.where(s["entry"].to_numpy() == "limit", -d, d)   # fade: entry on the zone's own side
        assert ((s["entry_level"].to_numpy() - settle[i]) * np.where(zone_side == 0, 1, np.where(s["entry"].to_numpy() == "limit", -d, d)) > 0).all()


def test_ablations_change_the_signal_set():
    ctx = _ctx()
    both = CF.signals(ctx.days, z=1.0, tol=0.15)
    lvl = CF.signals(ctx.days, z=1.0, tol=0.15, need="level")
    band = CF.signals(ctx.days, z=1.0, tol=0.15, need="band")
    assert len(lvl) > len(both) and len(band) >= len(both)


def test_no_lookahead_every_variant_and_ablation():
    ctx = _ctx(days=150, seed=5)
    f = FAMILIES["sigma_confluence"]
    cuts = cutoffs(ctx, n_random=6, seed=1)
    cases = f.variants()[::6] + [{**f.variants()[0], **ov} for ov in f.ablations.values()]
    fails = []
    for p in cases:
        fails += audit_family(f, ctx, p, cuts)
    assert fails == [], fails[:5]

"""Batch 7 day-hold families: signals come from completed sessions only and hold through the Lucid day."""
import numpy as np
import pandas as pd

from propfarm.lab.registry import FAMILIES, Context
from tests.synth import make


def test_panic_reversal_trades_after_big_down_days_only():
    m1, d1 = make(days=200, seed=5)
    ctx = Context(m1, d1)
    s = FAMILIES["panic_reversal"].signals(ctx, {"k": 1.0, "side": "long", "vol": "none", "exit": "flat"})
    assert len(s) > 0 and (s["direction"] == 1).all() and s["exit_time"].isna().all()
    et = pd.DatetimeIndex(s.index).tz_convert("America/New_York")
    assert ((et.hour == 18) & (et.minute == 0)).all()                    # the Lucid reopen


def test_panic_reversal_family_declares_no_time_shift_null():
    f = FAMILIES["panic_reversal"]
    assert "time_shift" not in f.nulls and set(f.nulls) == {"day_shuffle", "random_direction"}

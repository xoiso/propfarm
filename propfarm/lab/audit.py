"""Lookahead audit.

Strategy audit: for many cutoff times T, signals generated from ONLY the data closed by T must be identical to
the signals the full-data run produced with decision time <= T. Any difference means some feature, filter,
stop, target, trailing distance, exit schedule or size used information from after its decision time.

Engine audit: trades that closed before T must be identical whether or not bars after T exist.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ..data.sessions import ET
from ..engine.fast import Market, simulate_fast
from .registry import Context, Family


def cutoffs(ctx: Context, n_random: int = 12, seed: int = 0) -> list[pd.Timestamp]:
    """Random minute-aligned cutoffs plus session boundaries and the evening/overnight clocks new families use."""
    rng = np.random.default_rng(seed)
    idx = ctx.m1.index
    lo, hi = len(idx) // 5, len(idx) - 2
    out = [idx[i] for i in rng.integers(lo, hi, n_random)]
    days = pd.DatetimeIndex(idx[lo:hi].tz_convert(ET).normalize().unique())
    for clock in ("09:30", "09:45", "10:00", "15:30", "15:31", "15:46", "16:00", "18:00", "18:05", "18:06", "01:00",
                  "01:01"):                                # +1 min after decision clocks: truncate compares t < T
        d = days[rng.integers(0, len(days))]
        h, m = map(int, clock.split(":"))
        out.append((d + pd.Timedelta(hours=h, minutes=m)).tz_convert("UTC"))
    return sorted(out)


def _norm(s: pd.DataFrame) -> pd.DataFrame:
    s = s.copy()
    s.index = pd.DatetimeIndex(s.index).as_unit("ns").rename(None)
    for c in s.columns:
        if pd.api.types.is_datetime64_any_dtype(s[c]):
            s[c] = pd.to_datetime(s[c], utc=True).dt.as_unit("ns")
        if s[c].dtype == object:
            s[c] = s[c].astype(str)
    num = s.select_dtypes("number").columns
    s[num] = s[num].round(9)
    return s.sort_index()


def _dt(s: pd.DataFrame) -> pd.DataFrame:
    if not isinstance(s.index, pd.DatetimeIndex):
        if len(s):
            raise TypeError("strategy signals must be indexed by decision timestamp")
        s = s.set_axis(pd.DatetimeIndex([], tz="UTC"))
    return s


def _cmp(a: pd.DataFrame, b: pd.DataFrame) -> str | None:
    try:
        pd.testing.assert_frame_equal(_norm(a), _norm(b), check_dtype=False, check_freq=False, check_index_type=False)
        return None
    except AssertionError as e:
        return str(e).splitlines()[0][:160]


def audit(cases: list[tuple[Family, dict]], ctx: Context, cuts: list[pd.Timestamp]) -> list[str]:
    """Two independent checks per cutoff T, for every (family, params) case:
      poison:   future bars/daily rows randomized -> every signal decided at or before T must be unchanged
      truncate: future bars/daily rows removed    -> every signal decided before T must be unchanged
    Each cutoff's poisoned/truncated context is built once and shared by all cases."""
    full = [_dt(fam.signals(ctx, p)) for fam, p in cases]
    fails = []
    for j, T in enumerate(cuts):
        pc, tc = ctx.poison(T, seed=j), ctx.truncate(T)
        for (fam, params), f in zip(cases, full):
            ps = _dt(fam.signals(pc, params))
            err = _cmp(f[f.index <= T], ps[ps.index <= T])
            if err:
                fails.append(f"POISON {fam.key} {params} cutoff {T}: {err}")
            ts = _dt(fam.signals(tc, params))
            err = _cmp(f[f.index < T], ts[ts.index < T])
            if err:
                fails.append(f"TRUNCATE {fam.key} {params} cutoff {T}: {err}")
    return fails


def audit_family(fam: Family, ctx: Context, params: dict, cuts: list[pd.Timestamp]) -> list[str]:
    return audit([(fam, params)], ctx, cuts)


def audit_engine(mkt_full: Market, bars: pd.DataFrame, signals: pd.DataFrame, cost, cuts: list[pd.Timestamp]) -> list[str]:
    full = simulate_fast(mkt_full, signals, cost)
    fails = []
    for T in cuts:
        part = Market(bars[bars.index < T], mkt_full.cfg, early_close=mkt_full.early_close)
        tr = simulate_fast(part, signals[signals.index < T], cost)
        a = full[pd.to_datetime(full["exit_time"], utc=True) < T - pd.Timedelta(minutes=1)].reset_index(drop=True)
        b = tr[pd.to_datetime(tr["exit_time"], utc=True) < T - pd.Timedelta(minutes=1)].reset_index(drop=True)
        cols = ["entry_time", "exit_time", "direction", "entry_price", "exit_price", "exit_reason", "net_pnl"]
        if len(a) == 0 and len(b) == 0:
            continue
        err = _cmp(a[cols].set_index("entry_time"), b[cols].set_index("entry_time")) if len(a) == len(b) else "count"
        if err:
            fails.append(f"engine cutoff {T}: {len(a)} vs {len(b)} closed trades differ ({err})")
    return fails

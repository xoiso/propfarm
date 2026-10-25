"""Strategy family registry + the data context families read from.

A Family is fully specified BEFORE any test: hypothesis, parameter grid, component ablations. Its spec hash is
frozen at preregistration; changing anything means a new version (and new trials in the ledger).
"""
from __future__ import annotations

import hashlib
import inspect
import itertools
import json
from dataclasses import dataclass, field
from functools import cached_property
from typing import Callable

import numpy as np
import pandas as pd

from ..data.resample import resample
from ..data.sessions import ET, trading_day
from ..strategies import iv_walls as iv
from ..strategies import session as S
from ..strategies import sweep_reclaim as sr
from ..strategies import flows as F
from ..strategies import trend as T
from ..strategies import iso as ISO
from ..strategies import daily as DY
from ..strategies import rebalance as RB
from ..strategies import macro as MC
from ..strategies import gamma as GM
from ..strategies import confluence as CF
from ..strategies import common as _common
from ..strategies.common import Days


EXT_CLOSE_ET = pd.Timedelta(hours=16)   # an external daily row dated D (Yahoo) is D's 16:00 ET close
# Series published later than their date's close: available from (date 00:00 ET + offset). GEX dated D is published
# ~05:30 ET on D+1 (review 2026-09-28: the audit must not treat it as known at 16:00 D).
EXT_AVAIL = {"GEX": pd.Timedelta(hours=29, minutes=30)}


def ext_known(df: pd.DataFrame, T: pd.Timestamp, name: str | None = None) -> np.ndarray:
    """True for external daily rows that had been published by T (16:00 ET on their date unless EXT_AVAIL says)."""
    d = df.index.tz_localize(None) if df.index.tz is not None else df.index
    avail = (pd.DatetimeIndex(d).normalize().tz_localize(ET) + EXT_AVAIL.get(name, EXT_CLOSE_ET)).tz_convert("UTC")
    return np.asarray(avail <= T)


class Context:
    """Market data available to a strategy. `truncate(T)` gives exactly what was knowable at time T.
    `ext`: optional external DAILY series (e.g. Yahoo SPY/IEF, signals only), name -> OHLC frame, row dated D =
    D's 16:00 ET close."""

    def __init__(self, m1: pd.DataFrame, d1: pd.DataFrame, ext: dict | None = None):
        self.m1, self.d1 = m1, d1
        self.ext = dict(ext or {})

    @cached_property
    def m15(self):
        return resample(self.m1[["open", "high", "low", "close", "volume"]], "15m")

    @cached_property
    def h1(self):
        return resample(self.m1[["open", "high", "low", "close", "volume"]], "1h")

    @cached_property
    def days(self):
        return Days(self.m1, self.d1)

    @cached_property
    def first_bar(self) -> pd.Series:
        """First 1m bar time of each trading day."""
        return pd.Series(self.m1.index, index=trading_day(self.m1.index)).groupby(level=0).first()

    def poison(self, T: pd.Timestamp, seed: int = 0) -> "Context":
        """Same data, but every bar that had NOT closed by T (and every daily row of the unfinished and later
        trading days) is replaced with random prices. Signals decided at or before T must not change."""
        rng = np.random.default_rng(seed)
        m1 = self.m1.copy()
        fut = m1.index >= T
        if fut.any():
            k = fut.sum()
            base = m1["close"].to_numpy()[~fut][-1] if (~fut).any() else m1["close"].iloc[0]
            c = base * np.exp(np.cumsum(rng.normal(0, 0.004, k)))
            o = np.r_[base, c[:-1]]
            w = np.abs(rng.normal(0, 0.003, k)) * base
            m1.loc[fut, "open"], m1.loc[fut, "close"] = o, c
            m1.loc[fut, "high"] = np.maximum(o, c) + w
            m1.loc[fut, "low"] = np.minimum(o, c) - w
        td = pd.Timestamp(trading_day(pd.DatetimeIndex([T]))[0])
        d1 = self.d1.copy()
        d_idx = d1.index.tz_localize(None) if d1.index.tz is not None else d1.index
        futd = d_idx >= td
        if futd.any():
            f = np.exp(rng.normal(0, 0.03, futd.sum()))
            for col in ("open", "high", "low", "close"):
                d1.loc[futd, col] = d1.loc[futd, col].to_numpy() * f
        ext = {}
        for name, df in self.ext.items():
            df = df.copy()
            unk = ~ext_known(df, T, name)
            pool = df["close"].dropna().to_numpy() if "close" in df else np.array([])
            if unk.any() and len(pool):
                # values drawn from the series itself: can flip signs and ranks (a positive scale factor could not
                # change the sign of e.g. dealer gamma - review 2026-09-28)
                vals = rng.choice(pool, unk.sum())
                for col in ("open", "high", "low", "close"):
                    if col in df:
                        df.loc[unk, col] = vals
            ext[name] = df
        return Context(m1, d1, ext)

    def truncate(self, T: pd.Timestamp) -> "Context":
        """Bars that had CLOSED by T (1m bar at t closes at t+1m), and daily bars of COMPLETED trading days."""
        m1 = self.m1[self.m1.index + pd.Timedelta(minutes=1) <= T]
        td = pd.Timestamp(trading_day(pd.DatetimeIndex([T]))[0])
        d_idx = self.d1.index.tz_localize(None) if self.d1.index.tz is not None else self.d1.index
        return Context(m1, self.d1[d_idx < td], {n: df[ext_known(df, T, n)] for n, df in self.ext.items()})


ALL_NULLS = ("day_shuffle", "random_direction", "time_shift")


@dataclass
class Family:
    name: str
    version: int
    hypothesis: str
    grid: dict
    fn: Callable[[Context, dict], pd.DataFrame]
    ablations: dict = field(default_factory=dict)   # component -> param overrides that REMOVE it
    retired: bool = False    # evaluated under older frozen criteria; kept for the record, never re-run
    deps: tuple = ()         # modules whose full source is frozen into the spec (batch 4 on); editing them = new version
    nulls: tuple = ALL_NULLS  # null tests that apply; day-hold families drop time_shift (declared up front, in the spec)
    ext: tuple = ()          # external daily series the family reads (Context.ext); part of the spec when used

    def variants(self) -> list[dict]:
        return [dict(zip(self.grid, v)) for v in itertools.product(*self.grid.values())]

    def signals(self, ctx: Context, params: dict) -> pd.DataFrame:
        return self.fn(ctx, params)

    @property
    def key(self) -> str:
        return f"{self.name}@v{self.version}"

    def spec_hash(self) -> str:
        spec = {"name": self.name, "version": self.version, "hypothesis": self.hypothesis, "grid": self.grid,
                "ablations": self.ablations, "code": inspect.getsource(self.fn)}
        if self.deps:   # batch 4 on: the strategy module and the Days helpers are part of the frozen spec
            spec["deps"] = [inspect.getsource(m) for m in self.deps]
        if tuple(self.nulls) != ALL_NULLS:   # only non-default null sets enter the spec (older hashes unchanged)
            spec["nulls"] = list(self.nulls)
        if self.ext:
            spec["ext"] = list(self.ext)
        return hashlib.sha256(json.dumps(spec, sort_keys=True, default=str).encode()).hexdigest()[:16]

    def neighbours(self, params: dict) -> list[dict]:
        """One-step perturbations: each parameter moved to the adjacent grid value (both sides)."""
        out = []
        for k, vals in self.grid.items():
            i = vals.index(params[k])
            for j in (i - 1, i + 1):
                if 0 <= j < len(vals):
                    out.append({**params, k: vals[j]})
        return out


def _doc(obj) -> str:
    return " ".join((inspect.getdoc(obj) or "").split())


# v2 (2026-09-26): kill criteria v2 added LucidPro hard constraints; v1 registrations stay in the ledger as history.
# The v2 families were evaluated 2026-09-26 (0 PASS) and are RETIRED: kill criteria v3 (Lucid 16:45 flat) changed
# after their run, so re-testing any of them needs a new version and counts as new trials.
FAMILIES: dict[str, Family] = {f.name: f for f in [
    Family("orb", 2, _doc(S.ORB), S.ORB.GRID, lambda c, p: S.ORB.signals(c.days, **p),
           {"vol_filter": {"vol": "none"}, "trailing_stop": {"trail": "none"}, "profit_target": {"target": "none"}}),
    Family("intraday_momentum", 2, _doc(S.IntradayMomentum), S.IntradayMomentum.GRID,
           lambda c, p: S.IntradayMomentum.signals(c.days, **p),
           {"vol_filter": {"vol": "none"}, "threshold": {"thr": 0.0}, "late_confirm": {"confirm": "none"}}),
    Family("open_fade", 2, _doc(S.OpenFade), S.OpenFade.GRID, lambda c, p: S.OpenFade.signals(c.days, **p),
           {"vol_filter": {"vol": "none"}, "gap_filter": {"g": 0.0}, "open_delay": {"delay": 0}}),
    Family("iv_walls", 2, _doc(iv), iv.DEFAULT_GRID, lambda c, p: iv.signals(c.d1, c.m1.index, first_bar=c.first_bar, **p),
           {"rth_only": {"session": "all"}}),
    Family("sweep_reclaim", 2, _doc(sr), sr.DEFAULT_GRID, lambda c, p: sr.signals(c.m15, c.h1, **p),
           {"htf_bias": {"use_bias": False}, "ny_session": {"session": "all"}, "reclaim_buffer": {"reclaim_atr": 0.0}}),
]}
for _n in ("orb", "intraday_momentum", "open_fade", "iv_walls", "sweep_reclaim"):   # set apart: keeps spec hashes
    FAMILIES[_n].retired = True

# Batch 3 (2026-09-26): designed and frozen before any test, under kill criteria v3 (Lucid 16:45 flat enforced).
for _f in [
    Family("overnight_drift", 1, _doc(F.OvernightDrift), F.OvernightDrift.GRID,
           lambda c, p: F.OvernightDrift.signals(c.days, **p),
           {"weak_close_condition": {"cond": "always"}}),
    Family("turn_of_month", 1, _doc(F.TurnOfMonth), F.TurnOfMonth.GRID,
           lambda c, p: F.TurnOfMonth.signals(c.days, **p),
           {"month_turn_window": {"window": "all"}}),
    Family("late_day_momentum", 1, _doc(F.LateDayMomentum), F.LateDayMomentum.GRID,
           lambda c, p: F.LateDayMomentum.signals(c.days, **p),
           {"threshold": {"thr": 0.0}}),
    Family("noise_area", 1, _doc(F.NoiseArea), F.NoiseArea.GRID,
           lambda c, p: F.NoiseArea.signals(c.days, **p),
           {"vol_filter": {"vol": "none"}, "noise_band": {"mult": 0.0}}),
    Family("vwap_reversion", 1, _doc(F.VwapReversion), F.VwapReversion.GRID,
           lambda c, p: F.VwapReversion.signals(c.days, **p),
           {"vol_filter": {"vol": "none"}}),
]:
    FAMILIES[_f.name] = _f


def active() -> list[str]:
    return [n for n, f in FAMILIES.items() if not f.retired]

for _n in ("overnight_drift", "turn_of_month", "late_day_momentum", "noise_area", "vwap_reversion"):
    FAMILIES[_n].retired = True     # batch 3: evaluated 2026-09-27 on MNQ 2019-2025 (0 PASS); set apart: keeps hashes

# Batch 4 (2026-09-27): with-trend families, designed and frozen before any test on the MNQX 2010-2025 history.
for _f in [
    Family("trend_pullback", 1, _doc(T.TrendPullback), T.TrendPullback.GRID,
           lambda c, p: T.TrendPullback.signals(c.days, **p),
           {"trailing_exit": {"exit": "15:55"}}, deps=(T, _common)),
    Family("nr_breakout", 1, _doc(T.NarrowRangeBreakout), T.NarrowRangeBreakout.GRID,
           lambda c, p: T.NarrowRangeBreakout.signals(c.days, **p),
           {"compression_filter": {"n": 1, "inside": False}, "trailing_stop": {"trail": "none"}}, deps=(T, _common)),
    Family("trend_dip", 1, _doc(T.TrendDip), T.TrendDip.GRID,
           lambda c, p: T.TrendDip.signals(c.days, c.d1, **p),
           {"trend_filter": {"n": 0}}, deps=(T, _common)),
    Family("trend_day", 1, _doc(T.TrendDay), T.TrendDay.GRID,
           lambda c, p: T.TrendDay.signals(c.days, c.d1, **p),
           {"open_confirmation": {"confirm": "none"}, "trailing_stop": {"trail": "none"}}, deps=(T, _common)),
]:
    FAMILIES[_f.name] = _f

for _n in ("trend_pullback", "nr_breakout", "trend_dip", "trend_day"):
    FAMILIES[_n].retired = True     # batch 4: evaluated 2026-09-27 under kill criteria v3 (0 PASS); set apart: keeps hashes

# Batch 5 (2026-09-27): Iso's own level method, formalized from his rule answers (2026-09-11..19) and frozen before
# any test. Evaluated under kill criteria v4 on MNQX 2010-06..2025-08.
FAMILIES["iso_levels"] = Family(
    "iso_levels", 1, _doc(ISO), ISO.GRID, lambda c, p: ISO.signals(c.m1, **p),
    {"htf_bias": {"bias": "none"}, "respected_rule": {"respect": 0}, "rr_minimum": {"min_rr": 0.0},
     "chase_cap": {"chase": 1e9}}, deps=(ISO,))
FAMILIES["iso_levels"].retired = True   # evaluated 2026-09-27 under kill criteria v4: FAIL; set apart: keeps hash

# Batch 6 (2026-09-27): BREADTH REPLICATION. The three NQ families with a weakly positive walk-forward edge are re-run
# with IDENTICAL rule code, grid and ablations on the other Lucid equity-index futures (ES -> ESX as MES, RTY -> RTYX
# as M2K). Frozen before any ES or RTY data existed in this project. Run ONLY on ESX and RTYX:
#   python main.py lab run <name> --symbol ESX   /   --symbol RTYX
_REPL = ("REPLICATION (batch 6, frozen 2026-09-27 before any ES or RTY data existed here) of {orig} on other equity-"
         "index futures - identical rule code, grid and ablations; nothing re-tuned. A real effect should appear beyond "
         "NQ; one that lives only in NQ is likely noise. Candidate rule fixed now: PASS under kill criteria v5 on one "
         "market AND positive stitched-test net expectancy on the other. Tick note: rules round prices to 0.25 (the "
         "NQ/ES tick); RTY ticks 0.10, so RTY levels sit on a 0.25 grid (<= 0.15 pt off). Original hypothesis: ")
for _f in [
    Family("orb_x", 1, _REPL.format(orig="orb@v2") + _doc(S.ORB), S.ORB.GRID,
           lambda c, p: S.ORB.signals(c.days, **p),
           {"vol_filter": {"vol": "none"}, "trailing_stop": {"trail": "none"}, "profit_target": {"target": "none"}},
           deps=(S, _common)),
    Family("noise_area_x", 1, _REPL.format(orig="noise_area@v1") + _doc(F.NoiseArea), F.NoiseArea.GRID,
           lambda c, p: F.NoiseArea.signals(c.days, **p),
           {"vol_filter": {"vol": "none"}, "noise_band": {"mult": 0.0}}, deps=(F, _common)),
    Family("nr_breakout_x", 1, _REPL.format(orig="nr_breakout@v1") + _doc(T.NarrowRangeBreakout),
           T.NarrowRangeBreakout.GRID, lambda c, p: T.NarrowRangeBreakout.signals(c.days, **p),
           {"compression_filter": {"n": 1, "inside": False}, "trailing_stop": {"trail": "none"}}, deps=(T, _common)),
]:
    FAMILIES[_f.name] = _f
for _n in ("orb_x", "noise_area_x", "nr_breakout_x"):
    FAMILIES[_n].retired = True     # batch 6: evaluated 2026-09-28 on ESX + RTYX under v5 (0 PASS); keeps hashes

# Batch 7 (2026-09-28): day-hold families with an economic reason (paid-for risk or forced flow). Frozen before any
# run. Evaluated on MNQX, ESX and RTYX; candidate rule fixed now: PASS (kill criteria v5) on at least one market AND
# positive stitched-test net on the other two. Nulls: day_shuffle + random_direction (no time_shift: moving an
# 18:00 entry says nothing about a day-hold).
FAMILIES["panic_reversal"] = Family(
    "panic_reversal", 1, _doc(DY.PanicReversal), DY.PanicReversal.GRID,
    lambda c, p: DY.PanicReversal.signals(c.days, c.d1, **p),
    {"reversal_condition": {"k": 0.0}, "stress_filter": {"vol": "none"}}, deps=(DY, _common),
    nulls=("day_shuffle", "random_direction"))
FAMILIES["panic_reversal"].retired = True   # evaluated 2026-09-28 on MNQX/ESX/RTYX: not a candidate; keeps its hash

# Batch 8 (2026-09-28): month-end rebalancing flow (Harvey, Mazzoleni & Melone 2025). Frozen before any run and before
# the SPY/IEF data existed here. Evaluated on ESX (primary: pension equity is mostly S&P), MNQX and RTYX; candidate
# rule fixed now: PASS (kill criteria v5) on at least one market AND positive stitched-test net on the other two.
FAMILIES["month_end_rebalance"] = Family(
    "month_end_rebalance", 1, _doc(RB.MonthEndRebalance), RB.MonthEndRebalance.GRID,
    lambda c, p: RB.MonthEndRebalance.signals(c.days, c.ext["SPY"], c.ext["IEF"], **p),
    {"rebalance_signal": {"sig": "none"}, "month_end_timing": {"window": 23}}, deps=(RB, _common),
    nulls=("day_shuffle", "random_direction"), ext=("SPY", "IEF"))
FAMILIES["month_end_rebalance"].retired = True   # evaluated 2026-09-28 on ESX/MNQX/RTYX: FAIL x3; keeps its hash

# Batch 9 (2026-09-28): macro announcement premium. Frozen before any run; the research-period release calendar is
# frozen by hash inside the hypothesis text. Same markets and candidate rule as batches 7-8. Owner told: if this one
# fails too, the recommendation is to pause the Lucid bot research.
def _macro_hyp() -> str:
    from ..engine import vault as _v
    return _doc(MC.MacroAnnouncement) + f" [research-period calendar sha256 {MC.calendar_hash(str(_v.config()['start']))}]"


FAMILIES["macro_announcement"] = Family(
    "macro_announcement", 1, _macro_hyp(), MC.MacroAnnouncement.GRID,
    lambda c, p: MC.MacroAnnouncement.signals(c.days, **p),
    {"announcement_timing": {"events": "every"}}, deps=(MC, RB, _common),
    nulls=("day_shuffle", "random_direction"))
FAMILIES["macro_announcement"].retired = True   # evaluated 2026-09-28 on ESX/MNQX/RTYX: FAIL x3; keeps its hash

# Batch 10 (2026-09-28): dealer-gamma intraday momentum - NEW INFORMATION (SqueezeMetrics GEX), not a new price pattern.
# Frozen before the GEX data existed here. Same markets (ESX primary: S&P options), same candidate rule as batches 7-9.
FAMILIES["gamma_momentum"] = Family(
    "gamma_momentum", 1, _doc(GM.GammaMomentum), GM.GammaMomentum.GRID,
    lambda c, p: GM.GammaMomentum.signals(c.days, c.ext["GEX"], **p),
    {"gamma_filter": {"gamma": "any"}}, deps=(GM, RB, _common),
    nulls=("day_shuffle", "random_direction"), ext=("GEX",))
FAMILIES["gamma_momentum"].retired = True   # evaluated 2026-09-29 on ESX/MNQX/RTYX: FAIL/INCONCLUSIVE/FAIL; keeps hash

# Batch 11 (2026-10-25): SIGMA CONFLUENCE - owner's point that real traders combine stdev bands with key levels, which the
# lab had only tested separately (iv_walls = band alone; iso_levels / sweep_reclaim / liquidity = levels alone). Frozen
# before any run. Ablations need=level / need=band show whether the confluence adds anything over either piece.
# Evaluate on MNQX first, then ESX / RTYX (candidate rule as batches 7-10: PASS v5 on one AND positive stitched-test net
# on the other two). Never open the vault for it before a walk-forward PASS.
FAMILIES["sigma_confluence"] = Family(
    "sigma_confluence", 1, _doc(CF), CF.GRID, lambda c, p: CF.signals(c.days, **p),
    {"level_only": {"need": "level"}, "band_only": {"need": "band"}}, deps=(CF, _common))

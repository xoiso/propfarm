"""Sigma confluence - a key level that sits ON a volatility band is a stronger reaction zone than either alone.

Owner's point (2026-10-25): real traders combine stdev (expected-move) bands with key levels; the lab had tested
them only separately (iv_walls = band alone, iso_levels / sweep_reclaim / liquidity = levels alone).

Rule, decided at 09:30 ET from information that existed before the open:
  bands   prior settle +/- z * sp (sp = prior 20-day realized daily volatility in index points; points on the
          stored back-adjusted series, so level distances are exact in every year)
  levels  prior session (09:30-16:00) high / low and the overnight (18:00-09:30) high / low
  zone    an UPPER level within tol * sp of the UPPER band (or a LOWER level within tol * sp of the LOWER band).
          The zone spans from the nearer to the farther of the two prices; if both levels qualify on a side, the
          one closest to the band is used.
  fade    limit order at the zone's near edge (short above, long below); stop stop * sp beyond the far edge;
          target 1R / 2R.   follow = stop order one tick beyond the far edge, trading THROUGH the zone; stop
          stop * sp back inside; target 1R / 2R.
Orders live 09:30 -> 15:00; every trade leaves by 15:55 (and the engine's Lucid flat). One trade per day (OCO).
Ablations: need="level" (levels alone, no band requirement) and need="band" (bands alone) - if the confluence adds
nothing over either piece, the combination is not a finding.
No lookahead: bands use daily rows strictly before the day; levels use bars that closed before 09:30.
"""
from __future__ import annotations

import itertools

import numpy as np
import pandas as pd

from .common import TICK, Days, frame, rnd

UNTIL = "15:00"
CLOSE = "15:55"
MIN_RISK = 4 * TICK

GRID = {
    "z": [1.0, 1.645],
    "tol": [0.15, 0.30],
    "mode": ["fade", "follow"],
    "stop": [0.25, 0.5],
    "target": ["1R", "2R"],
    "need": ["both"],
}


def grid(g: dict = GRID) -> list[dict]:
    return [dict(zip(g, v)) for v in itertools.product(*g.values())]


def _span(t_dec, days: Days, i: int) -> int:
    end = days.ts(UNTIL)[i]
    if pd.isna(end) or pd.isna(t_dec):
        return 1
    return int(max((end - t_dec) / pd.Timedelta(minutes=1), 1))


def signals(days: Days, z: float = 1.645, tol: float = 0.15, mode: str = "fade", stop: float = 0.25,
            target: str = "1R", need: str = "both") -> pd.DataFrame:
    sp = (days.sigma * days.prev_settle).to_numpy()
    settle = days.prev_settle.to_numpy()
    pdh, pdl = days.range_between("09:30", "16:00")
    pdh, pdl = np.r_[np.nan, pdh[:-1]], np.r_[np.nan, pdl[:-1]]          # the PRIOR session
    onh, onl = days.range_between("18:00", "09:30")                       # 18:00 the evening before -> 09:30
    t_dec = days.ts("09:30")
    t_close = days.ts(CLOSE)
    tgt_r = {"1R": 1.0, "2R": 2.0}[target]
    rows = []

    def add(i: int, side: int, near: float, far: float) -> None:
        """side -1 = upper zone, +1 = lower zone. near = edge touched first, far = the deeper edge."""
        if mode == "fade":
            d = side                                                      # against the push into the zone
            entry, kind = float(rnd(near, up=(d == -1))), "limit"
            st = float(rnd(far - d * stop * sp[i], up=(d == -1)))
        else:
            d = -side                                                     # through the zone
            entry, kind = float(rnd(far + d * TICK, up=(d == 1))), "stop"
            st = float(rnd(entry - d * stop * sp[i], up=(d == -1)))
        risk = (entry - st) * d
        if not np.isfinite(risk) or risk < MIN_RISK or pd.isna(t_dec[i]):
            return
        tg = float(rnd(entry + d * tgt_r * risk, up=(d == 1)))
        rows.append({"time": t_dec[i], "direction": d, "entry": kind, "entry_level": entry, "stop": st,
                     "target": tg, "exit_time": t_close[i], "max_hold": np.nan,
                     "valid_bars": _span(t_dec[i], days, i), "oco": i})

    for i in range(len(sp)):
        if not (np.isfinite(sp[i]) and sp[i] > 0 and np.isfinite(settle[i])):
            continue
        tolpts = tol * sp[i]
        bands = {-1: settle[i] + z * sp[i], 1: settle[i] - z * sp[i]}
        levels = {-1: (pdh[i], onh[i]), 1: (pdl[i], onl[i])}
        for side in (-1, 1):
            band = bands[side]
            lv_ok = [lv for lv in levels[side] if np.isfinite(lv)]
            if need == "band":
                zones = [(band, band)]
            elif need == "level":
                zones = [(lv, lv) for lv in lv_ok]
            else:
                near_lv = [lv for lv in lv_ok if abs(lv - band) <= tolpts]
                if not near_lv:
                    continue
                lv = min(near_lv, key=lambda x: abs(x - band))
                lo, hi = min(lv, band), max(lv, band)
                zones = [(lo, hi) if side == -1 else (hi, lo)]            # (near, far)
            for near, far in zones:
                # the zone must lie beyond the prior settle on its own side (a level can sit on the wrong side)
                if (side == -1 and near <= settle[i]) or (side == 1 and near >= settle[i]):
                    continue
                add(i, side, near, far)
    return frame(rows)

"""Batch 7 (2026-09-28): DAY-HOLD families built on WHY someone would pay us, not on chart patterns.

After 526 intraday tests (0 PASS; simple intraday price rules earn ~0 before costs), the owner asked for a different
way of thinking. These families hold one Lucid trading day (enter at the 18:00 ET reopen, leave at 09:25 or at the
engine's 16:44 Lucid flat), so the ~$3 round trip is small next to a ~$300 daily move, and each is motivated by a
paid-for risk or a forced flow. Decisions use only completed sessions (Days / asof_before).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .common import Days, asof_before, frame

FAR = 1e9


def _daily_ret_z(days: Days, d1: pd.DataFrame) -> np.ndarray:
    """Return of the LAST COMPLETED session in units of its prior 20-session volatility, as of each trading day."""
    c = d1["close"].copy()
    c.index = c.index.tz_localize(None) if c.index.tz is not None else c.index
    lr = np.log(c).diff()
    sig_prev = lr.rolling(20, min_periods=20).std().shift(1)        # volatility BEFORE that session
    return asof_before(lr / sig_prev, days.days).to_numpy()


class PanicReversal:
    """Liquidity-provision reversal (Nagel 2012, 'Evaporating Liquidity', RFS; Campbell, Grossman & Wang 1993).
    Hypothesis: a large one-day selloff is partly forced selling; whoever buys from the sellers is paid a premium,
    and that premium is larger when markets are stressed (high volatility). So after a big down session, holding a long
    through the next Lucid day earns more than holding on a random day. Counter-view: in crashes momentum wins and
    the reversal buyer is run over (2008, 2020, 2022 losses).
    Rules: z = last completed session's return / its prior 20-session daily volatility. If z <= -k: long at the
    18:00 reopen. side = both also shorts after z >= +k (the up-day mirror; the literature says it is weaker).
    vol = high: only when the prior 20-day volatility is above its 1-year median (the 'stress' condition).
    exit = 09:25 (the overnight part only) | flat (hold to the 16:44 Lucid flat). No stop (the Lucid daily loss limit
    is enforced inside every simulated eval). Ablation: k = 0 -> every day (long every day for side=long; for
    side=both, against yesterday's direction every day)."""
    name = "panic_reversal"
    GRID = {"k": [1.0, 1.5, 2.0], "side": ["long", "both"], "vol": ["none", "high"], "exit": ["09:25", "flat"]}

    @staticmethod
    def signals(days: Days, d1: pd.DataFrame, k=1.5, side="long", vol="none", exit="flat"):
        z = _daily_ret_z(days, d1)
        pct = days.sig_pct.to_numpy()
        t_in = days.ts("18:00")
        t_out = days.ts("09:25") if exit == "09:25" else None
        rows = []
        for i in range(len(z)):
            if not np.isfinite(z[i]) or pd.isna(t_in[i]):
                continue
            if vol == "high" and not (pct[i] >= 0.5):
                continue
            if k > 0:
                d = 1 if z[i] <= -k else (-1 if (side == "both" and z[i] >= k) else 0)
            else:
                d = 1 if side == "long" else (-1 if z[i] > 0 else 1)
            if d == 0:
                continue
            rows.append({"time": t_in[i], "direction": d, "entry": "market", "stop": -FAR * d, "target": FAR * d,
                         "exit_time": t_out[i] if t_out is not None else pd.NaT})
        return frame(rows)

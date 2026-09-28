"""Data validator. Hard failures raise; soft issues are reported.

Hard: unsorted/duplicate timestamps, NaNs, OHLC inconsistency, non-positive raw prices,
      too many bad prints, unadjusted roll jumps, coverage below threshold.
Soft: large intra-session gaps (listed), zero-volume bars.
Survivorship bias: N/A for continuous futures, crypto majors and SPY/QQQ (index ETFs don't delist);
it becomes a hard requirement if a stock universe is ever added.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .sessions import ET


class DataValidationError(Exception):
    pass


@dataclass
class Report:
    symbol: str
    bars: int
    start: str
    end: str
    hard: list[str] = field(default_factory=list)
    soft: list[str] = field(default_factory=list)
    stats: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not self.hard

    def __str__(self) -> str:
        lines = [f"[{'PASS' if self.ok else 'FAIL'}] {self.symbol}: {self.bars:,} bars {self.start} -> {self.end}"]
        lines += [f"  {k}: {v}" for k, v in self.stats.items()]
        lines += [f"  HARD: {h}" for h in self.hard] + [f"  soft: {s}" for s in self.soft]
        return "\n".join(lines)


def _futures_open(ts: pd.DatetimeIndex) -> np.ndarray:
    """True where CME equity futures are normally open (ignores exchange holidays)."""
    et = ts.tz_convert(ET)
    h, wd = et.hour, et.weekday
    maint = h == 17
    weekend = (wd == 5) | ((wd == 4) & (h >= 17)) | ((wd == 6) & (h < 18))
    return ~(maint | weekend)


def validate(df: pd.DataFrame, symbol: str, kind: str = "futures", bar_minutes: int = 1,
             spike_sigma: float = 20.0, max_bad_prints: int = 5, min_coverage: float = 0.80,
             verified_rolls=None) -> Report:
    """verified_rolls: roll timestamps whose back-adjustment the builder proved EXACT (continuous move == the new
    contract's own move). A large move there is a real market move (e.g. ES 2020-03-16, COVID), not an error."""
    r = Report(symbol, len(df), str(df.index.min()), str(df.index.max()))
    if df.empty:
        r.hard.append("empty frame")
        return r
    idx = df.index
    if idx.tz is None:
        r.hard.append("index is not timezone-aware (must be UTC)")
    if not idx.is_monotonic_increasing:
        r.hard.append("timestamps not sorted")
    if idx.has_duplicates:
        r.hard.append(f"{idx.duplicated().sum()} duplicate timestamps")
    ohlc = df[["open", "high", "low", "close"]]
    if ohlc.isna().any().any():
        r.hard.append(f"{int(ohlc.isna().any(axis=1).sum())} bars with NaN prices")
    bad = (df["high"] < ohlc[["open", "close"]].max(axis=1) - 1e-9) | (df["low"] > ohlc[["open", "close"]].min(axis=1) + 1e-9)
    if bad.any():
        r.hard.append(f"{int(bad.sum())} bars where high/low don't contain open/close, first {bad.idxmax()}")
    raw_low = df["low"] - df["adj"] if "adj" in df else df["low"]
    if (raw_low <= 0).any():
        r.hard.append(f"{int((raw_low <= 0).sum())} non-positive raw prices")

    # Bad prints: a huge move that immediately reverses AND is disconnected from the next bar (the next bar
    # opens back near the old price) or printed on unusually thin volume. Genuine news whipsaws (CPI, NFP at
    # 08:30 ET) reverse too, but trade continuously on heavy volume - those are real and must stay.
    c = df["close"]
    ret = np.log(c.where(c > 0)).diff()
    mad = (ret - ret.median()).abs().rolling(500, min_periods=50).median() * 1.4826
    z = (ret / mad.replace(0, np.nan)).abs()
    reversal = (z > spike_sigma) & (z.shift(-1) > spike_sigma) & (np.sign(ret) != np.sign(ret.shift(-1)))
    move = (c - c.shift(1)).abs()
    disconnected = (df["open"].shift(-1) - c).abs() > 0.75 * move
    if "volume" in df and (df["volume"] > 0).any():
        typical = df["volume"].rolling(30, min_periods=5).median().shift(1)
        thin = df["volume"] < 0.25 * typical
    else:
        thin = pd.Series(False, index=df.index)
    spikes = reversal & (disconnected | thin)
    roll = df["roll"].fillna(False).astype(bool) if "roll" in df else None
    if roll is not None:
        spikes &= ~roll
    r.stats["bad_prints"] = int(spikes.sum())
    r.stats["news_whipsaws_kept"] = int((reversal & ~spikes).sum())
    if spikes.sum() > max_bad_prints:
        r.hard.append(f"{int(spikes.sum())} spike bad prints (first {spikes.idxmax()})")
    elif spikes.any():
        r.soft.append(f"{int(spikes.sum())} spike bad prints at {list(spikes[spikes].index[:5])}")

    # Roll integrity: after back-adjustment, the return across each roll bar must look ordinary FOR ITS KIND OF BAR.
    # A roll right after a break is compared with other breaks of similar length - weekend/holiday closures (> 24h)
    # with each other, daily reopens with each other - never with 1-minute moves or with the much smaller daily
    # reopen gaps: a real weekend news gap is not an adjustment error. (The exact check is in the builder:
    # continuous.roll_residuals compares each roll with the new contract's own move.)
    if roll is not None and roll.any():
        gap = pd.Series(df.index, index=df.index).diff()
        long_gap = gap > pd.Timedelta(hours=24)
        short_gap = (gap > pd.Timedelta(minutes=30)) & ~long_gap

        def _mad(mask, min_n=8):
            x = ret[mask].dropna()
            m = float((x - x.median()).abs().median() * 1.4826) if len(x) >= min_n else np.nan
            return m if m > 0 else np.nan

        any_gap = long_gap | short_gap
        m_any = _mad(any_gap)
        m_long, m_short = _mad(long_gap), _mad(short_gap)
        m_long = m_long if m_long == m_long else m_any          # too few weekends in the sample: all breaks
        m_short = m_short if m_short == m_short else m_any
        z_long = (ret / m_long).abs() if m_long == m_long else z  # too few breaks at all: 1-minute moves
        z_short = (ret / m_short).abs() if m_short == m_short else z
        rz = pd.Series(np.where(long_gap, z_long, np.where(short_gap, z_short, z)), index=df.index)[roll]
        r.stats["rolls"] = int(roll.sum())
        r.stats["max_roll_z"] = round(float(rz.max()), 1) if rz.notna().any() else None
        jumps = rz[rz > 10]
        if verified_rolls is not None and len(jumps):
            ok = pd.DatetimeIndex(pd.to_datetime(list(verified_rolls), utc=True))
            real = jumps[jumps.index.isin(ok)]
            jumps = jumps[~jumps.index.isin(ok)]
            if len(real):
                r.soft.append(f"{len(real)} large moves on roll bars verified exact by the builder (real market "
                              f"moves, kept) at {list(real.index[:5])}")
        if len(jumps):
            r.hard.append(f"{len(jumps)} roll jumps look unadjusted (z>10) at {list(jumps.index[:5])}")
    elif kind == "futures":
        r.soft.append("no roll column: cannot verify back-adjustment (vendor continuous series?)")

    # Coverage and gaps.
    step = pd.Timedelta(minutes=bar_minutes)
    if kind == "futures":
        full = pd.date_range(idx.min().floor(step), idx.max(), freq=step, tz=idx.tz)
        expected = full[_futures_open(full)]
    elif kind == "crypto":
        expected = pd.date_range(idx.min(), idx.max(), freq=step, tz=idx.tz)
    else:  # equities RTH only
        full = pd.date_range(idx.min().floor(step), idx.max(), freq=step, tz=idx.tz)
        et = full.tz_convert(ET)
        hm = et.hour + et.minute / 60
        expected = full[(et.weekday < 5) & (hm >= 9.5) & (hm < 16)]
    cov = len(idx.intersection(expected)) / max(len(expected), 1)
    r.stats["coverage"] = f"{cov:.1%} of expected {bar_minutes}m bars"
    if cov < min_coverage:
        r.hard.append(f"coverage {cov:.1%} < {min_coverage:.0%}")
    gaps = pd.Series(idx[1:] - idx[:-1], index=idx[1:])
    big = gaps[gaps > pd.Timedelta(minutes=30)]
    if kind == "futures" and len(big):
        # Keep gaps whose start is inside normal trading hours (weekend/maintenance are expected).
        starts = big.index - big.values + step
        big = big[_futures_open(pd.DatetimeIndex(starts))]
    r.stats["gaps_over_30m"] = int(len(big))
    if len(big):
        top = big.sort_values(ascending=False).head(5)
        r.soft.append("largest gaps (incl. holidays): " + ", ".join(f"{t} ({g})" for t, g in top.items()))
    zero = int((df["volume"] == 0).sum()) if "volume" in df else 0
    if zero:
        r.soft.append(f"{zero} zero-volume bars")
    return r


def validate_or_raise(df: pd.DataFrame, symbol: str, **kw) -> Report:
    r = validate(df, symbol, **kw)
    if not r.ok:
        raise DataValidationError(str(r))
    return r

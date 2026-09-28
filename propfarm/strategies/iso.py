"""iso_levels - mechanical translation of Iso's OWN rule answers (his notes 2026-09-11 .. 2026-09-19), designed and
frozen 2026-09-27 before any test of it. The earlier sweep_reclaim family (FAIL 2026-09-26) used a liquidity-SWEEP
reading and fixed-bar pivots; this one follows his later, fuller answers.

Hypothesis (Iso): price respects levels it has avoided. When price comes back to a respected swing level and starts
moving off it, entering WITH price (break of the prior bar) toward the next untaken swing (the liquidity) gives
trades of R:R >= 1-2 with enough winners to be profitable, best in the direction of the higher-timeframe trend.
Counter-view: 'respected levels' are folklore; returns to old levels are coin flips and the break entry chases.

Rules (his words -> formal; [fill] = a number he did not give, chosen before any test):
- Swing (his): a low price spikes into but doesn't stay at; it counts once price reclaims k x ATR(14) above it,
  no bar-count limit -> causal ATR zigzag on 30m bars. k = 1 or 2 [fill: grid].
- Respected level (his): untouched for 20 bars after it formed (counted from the bar that confirmed the swing).
  'Touch' = within 0.25 x ATR of the level [fill]. Touched inside those 20 bars, or traded through ever -> dead.
- Levels and target swings confirmed more than 1,840 bars ago (8 weeks of 30m bars = his 7-8 week working window)
  are forgotten [fill].
- Setup: the first return to a respected level (a bar's low within 0.25 ATR above a support, not below it).
- Entry (his): with price, once it is moving off the level: a 30m bar (the touch bar or one of the next 4 [fill])
  closes up while holding the level -> buy-stop 1 tick above its high, live for the next 30 one-minute bars (a
  minute without trades has no bar, so rarely a little longer than 30 minutes). Mirror for
  shorts. Every order from one level shares an OCO group: at most one trade per level.
- 'Missed the good move already' (his disqualifier) is carried by his minimum R:R: with R:R >= 1 the entry cannot
  be past the midpoint between stop and target. Plus a sanity cap: entry at most 2 x ATR from the level [fill; a
  1-ATR cap was tried first and rejected before any P&L was seen: the rejection bar off the level itself spans ~1
  ATR, so it removed 85% of valid triggers - counts only, scratchpad funnel 2026-09-27].
- Stop (his): beyond the respected level: level - max(0.1 ATR, 2 ticks) [fill: buffer].
- Target (his): the liquidity - nearest untaken confirmed swing high above the entry (swing low below for shorts),
  1 tick before it. No such swing -> no trade. Minimum R:R (his): 1 or 2 (grid). Risk >= 4 ticks.
  No partials, no moving the target (his 2026-09-11 decision): every trade ends at stop, target or the Lucid flat.
- Bias (grid): 'htf' = only in the higher-timeframe direction: 1h structure (last two swing lows AND last two swing
  highs rising = up, both falling = down, else none; swings with the same k), unless the 1h is 'shaky' (his: no net
  displacement over his ~7-8 week 1h window -> |last - first close| of the last 800 closed 1h bars < 1/3 of their
  high-low range [fill]); then the 4h structure.
  'none' = his branch (b): trade the level whichever way it points, regardless of the higher timeframe.
- Any hours (his). The engine enforces Lucid: flat at 16:44 ET, no entries 16:44-18:00.
- Not modelled: the news filter (no calendar yet), the daily profit-target stop, partial exits.
Higher-timeframe bars are used only once CLOSED; swings only from the bar that confirms them.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

TICK = 0.25
AGG = {"open": "first", "high": "max", "low": "min", "close": "last"}
GRID = {"k": [1.0, 2.0], "bias": ["htf", "none"], "min_rr": [1.0, 2.0]}


def bars(m1: pd.DataFrame, rule: str) -> pd.DataFrame:
    """OHLC bars labelled by open time; `close_t` = when the bar is complete."""
    b = m1[list(AGG)].resample(rule, label="left", closed="left").agg(AGG).dropna(subset=["open"])
    b["close_t"] = b.index + pd.Timedelta(rule)
    if len(m1):   # an unfinished last bar is not a bar yet (matters for a live bot replaying this code)
        b = b[b["close_t"] <= m1.index[-1] + pd.Timedelta(minutes=1)]
    return b


def atr(b: pd.DataFrame, n: int = 14) -> np.ndarray:
    pc = b["close"].shift()
    tr = pd.concat([b["high"] - b["low"], (b["high"] - pc).abs(), (b["low"] - pc).abs()], axis=1).max(axis=1)
    return tr.rolling(n, min_periods=n).mean().to_numpy(float)


def zigzag(h: np.ndarray, l: np.ndarray, a: np.ndarray, k: float) -> list[tuple[int, float, int, int]]:
    """Causal ATR zigzag -> swings (kind +1 high / -1 low, value, bar of the extreme, bar that confirmed it).
    A low is confirmed when a LATER bar's high is >= low + k x ATR (ATR of the confirming bar); a high mirrors it.
    A bar that makes a new extreme never confirms the reversal itself (intrabar order unknown)."""
    out = []
    n = len(h)
    mode = 0                       # 0 = undecided, +1 = up leg (tracking a high), -1 = down leg (tracking a low)
    lo_v, lo_i, hi_v, hi_i = np.inf, -1, -np.inf, -1
    for i in range(n):
        ai = a[i]
        if mode >= 0 and h[i] > hi_v:
            hi_v, hi_i = h[i], i
        if mode <= 0 and l[i] < lo_v:
            lo_v, lo_i = l[i], i
        if not np.isfinite(ai) or ai <= 0:
            continue
        if mode <= 0 and lo_i >= 0 and lo_i < i and h[i] >= lo_v + k * ai:
            out.append((-1, float(lo_v), lo_i, i))
            mode = 1
            hi_v, hi_i = float(h[lo_i + 1:i + 1].max()), lo_i + 1 + int(np.argmax(h[lo_i + 1:i + 1]))
            continue
        if mode >= 0 and hi_i >= 0 and hi_i < i and l[i] <= hi_v - k * ai:
            out.append((1, float(hi_v), hi_i, i))
            mode = -1
            lo_v, lo_i = float(l[hi_i + 1:i + 1].min()), hi_i + 1 + int(np.argmin(l[hi_i + 1:i + 1]))
    return out


def structure(b: pd.DataFrame, k: float) -> pd.Series:
    """+1 up (last two swing lows and highs both rising), -1 down (both falling), 0 otherwise; indexed by close_t."""
    h, l = b["high"].to_numpy(float), b["low"].to_numpy(float)
    sw = zigzag(h, l, atr(b), k)
    val = np.zeros(len(b))
    lows, highs = [], []
    j = 0
    for i in range(len(b)):
        while j < len(sw) and sw[j][3] == i:
            (lows if sw[j][0] == -1 else highs).append(sw[j][1])
            j += 1
        if len(lows) >= 2 and len(highs) >= 2:
            up = lows[-1] > lows[-2] and highs[-1] > highs[-2]
            dn = lows[-1] < lows[-2] and highs[-1] < highs[-2]
            val[i] = 1 if up else (-1 if dn else 0)
    return pd.Series(val, index=pd.DatetimeIndex(b["close_t"]))


def _asof(s: pd.Series, t: pd.DatetimeIndex, fill=np.nan) -> np.ndarray:
    """Value of `s` (indexed by completion time) at the last completion <= t."""
    p = s.index.searchsorted(t, side="right") - 1
    return np.where(p >= 0, s.to_numpy()[np.clip(p, 0, None)], fill)


def htf_bias(m1: pd.DataFrame, k: float, t: pd.DatetimeIndex, window: int = 800, shaky_below: float = 1 / 3) -> np.ndarray:
    h1, h4 = bars(m1, "1h"), bars(m1, "4h")
    tr1, tr4 = structure(h1, k), structure(h4, k)
    c = h1["close"]
    rng = h1["high"].rolling(window, min_periods=window).max() - h1["low"].rolling(window, min_periods=window).min()
    disp = (c - c.shift(window - 1)).abs() / rng           # first vs last close of the 800-bar window
    shaky = pd.Series((~(disp >= shaky_below)).to_numpy(), index=pd.DatetimeIndex(h1["close_t"]))  # NaN -> shaky
    b1, b4, sk = _asof(tr1, t, 0), _asof(tr4, t, 0), _asof(shaky.astype(float), t, 1)
    return np.where(sk > 0.5, b4, b1)


def signals(m1: pd.DataFrame, k: float = 1.0, bias: str = "htf", min_rr: float = 1.0, respect: int = 20,
            chase: float = 2.0, touch: float = 0.25, arm_bars: int = 4, max_age: int = 1840,
            tf: str = "30min") -> pd.DataFrame:
    b = bars(m1, tf)
    o, h, l, c = (b[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    a = atr(b)
    t_close = pd.DatetimeIndex(b["close_t"])
    sw = zigzag(h, l, a, k)
    bias_at = htf_bias(m1, k, t_close) if bias == "htf" else np.zeros(len(b))
    valid = int(pd.Timedelta(tf) / pd.Timedelta("1min"))
    levels = []            # dicts: d (+1 support / -1 resistance), L, s, c, state, armed
    untaken = {1: [], -1: []}   # confirmed swing highs (+1) / lows (-1) not yet traded through: (value, bar)
    rows = []
    j = 0
    for i in range(len(b)):
        ai = a[i]
        # 1) this bar's price action against existing levels and liquidity (levels confirmed AT this bar come later)
        untaken[1] = [(v, cf) for v, cf in untaken[1] if h[i] <= v and i - cf <= max_age]
        untaken[-1] = [(v, cf) for v, cf in untaken[-1] if l[i] >= v and i - cf <= max_age]
        keep = []
        for lv in levels:
            d, L = lv["d"], lv["L"]
            if (d == 1 and l[i] < L) or (d == -1 and h[i] > L) or i - lv["c"] > max_age:
                continue                                           # traded through (or out of his window): dead
            tol = touch * ai if np.isfinite(ai) else 0.0
            touched = (l[i] <= L + tol) if d == 1 else (h[i] >= L - tol)
            if lv["state"] == "young":
                if i - lv["c"] <= respect:                        # still earning respect:
                    if not touched:                                # untouched -> keep waiting
                        keep.append(lv)                            # touched -> dead (not respected)
                    continue
                lv["state"] = "respected"
            if lv["state"] == "respected" and touched:
                lv["state"], lv["armed"] = "armed", i
            if lv["state"] == "armed":
                if i - lv["armed"] > arm_bars:
                    continue                                       # setup passed without a trigger: used up
                moving_off = (c[i] > o[i]) if d == 1 else (c[i] < o[i])
                if moving_off and np.isfinite(ai) and (bias == "none" or bias_at[i] == d):
                    _order(rows, d, L, i, h, l, ai, untaken, min_rr, chase, t_close, lv["s"], valid)
            keep.append(lv)
        levels = keep
        # 2) swings confirmed by this bar become levels / liquidity from the next bar on
        while j < len(sw) and sw[j][3] == i:
            kind, v, s, cf = sw[j]
            levels.append({"d": -kind, "L": v, "s": s, "c": cf, "state": "young", "armed": -1})
            untaken[kind].append((v, cf))
            j += 1
    if not rows:
        return pd.DataFrame(columns=["direction", "entry", "entry_level", "stop", "target", "valid_bars", "oco"],
                            index=pd.DatetimeIndex([], tz="UTC", name="time"))
    return pd.DataFrame(rows).set_index("time").sort_index(kind="stable")


def _order(rows, d, L, i, h, l, ai, untaken, min_rr, chase, t_close, level_bar, valid):
    entry = h[i] + TICK if d == 1 else l[i] - TICK
    if (entry - L) * d > chase * ai:
        return                                                     # missed the good move already
    buf = max(0.1 * ai, 2 * TICK)
    stop = np.floor((L - buf) / TICK) * TICK if d == 1 else np.ceil((L + buf) / TICK) * TICK
    risk = (entry - stop) * d
    liq = [v for v, _ in untaken[d] if (v - entry) * d > 0]
    if not liq or risk < 4 * TICK:
        return
    tgt = (min(liq) - TICK) if d == 1 else (max(liq) + TICK)
    if (tgt - entry) * d < min_rr * risk:
        return
    rows.append({"time": t_close[i], "direction": d, "entry": "stop", "entry_level": float(entry),
                 "stop": float(stop), "target": float(tgt), "valid_bars": valid,
                 "oco": int(level_bar) * 2 + (1 if d == 1 else 0)})

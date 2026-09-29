"""screen1500 (2026-09-28, owner: "1500 more strategies, all different, think outside the box").

A fixed grammar of NON-chart-pattern rules: a rule = 1 or 2 boolean CONDITIONS (AND) + a DIRECTION + a holding
WINDOW, one micro, market orders, no stop/target (Lucid's own limits are separate). 1500 rules are drawn with a fixed
seed before any rule touches market data. Condition families:
  calendar     day of week, turn of month, mid-month, options-expiration weeks, holidays, FOMC/CPI/jobs days, moon
               phase (Dichev & Janes 2003), Monday after a clock change (Kamstra et al. 2000), Halloween/Santa/January,
               quarter-end week, Friday the 13th                               - known in advance (no market data)
  own market   last session's return (z), 3/5/20-day return ranks, streaks, 50/200-day averages, near 1-year high or
               in a 10% drawdown, volatility rank / expansion / compression, NR7 / inside day, close location, volume
                                                                                - completed sessions only
  cross-asset  VIX level and jumps, VIX/VIX3M term structure, dollar (DXY) jumps and trend, 10y yield (TNX) jumps,
               bonds (TLT) 5-day rank, junk bonds (HYG) jumps and HYG-vs-SPY divergence, stock-bond correlation sign
                                                                                - Yahoo closes before the session
  cross-index  Nasdaq minus S&P futures return (1 day z, 20-day rank)           - completed sessions only
  intraday     overnight / Asia / Europe session moves, overnight range and volume, morning move, day-so-far move
                                                                                - only for windows that start after
Windows: day 18:00->16:44 flat | overnight 18:00->09:25 | asia 18:00->02:00 | europe 02:00->09:25 |
cash 09:30->15:55 | open_hour 09:30->10:30 | midday 12:00->15:00 | last_hour 15:00->15:55. Only NYSE trading days.
All times US/Eastern; the CME session labelled D opens 18:00 ET the evening before D.
"""
from __future__ import annotations

import itertools
from collections import OrderedDict

import numpy as np
import pandas as pd

from .common import Days, asof_before, frame
from .macro import load_calendar
from .rebalance import NYSE_SPECIAL_CLOSURES, nyse_holidays, nyse_open

FAR = 1e9
SEED = 20260929
N_SINGLE, N_PAIR = 500, 1000
EXT = ("VIX", "VIX3M", "DXY", "TNX", "TLT", "HYG", "SPY", "FUT_NQ", "FUT_ES")

WINDOWS = OrderedDict([("day", ("18:00", None)), ("overnight", ("18:00", "09:25")), ("asia", ("18:00", "02:00")),
                       ("europe", ("02:00", "09:25")), ("cash", ("09:30", "15:55")), ("open_hour", ("09:30", "10:30")),
                       ("midday", ("12:00", "15:00")), ("last_hour", ("15:00", "15:55"))])
_SM = {"18:00": 0, "02:00": 480, "09:30": 930, "12:00": 1080, "15:00": 1260}   # minutes after the 18:00 open

# name -> (group, known-from clock, rare). rare = expected on <= ~6% of days by construction: singles only.
COND = OrderedDict()
for _n, _g, _r in [
    ("dow_mon", "dow", 0), ("dow_tue", "dow", 0), ("dow_wed", "dow", 0), ("dow_thu", "dow", 0), ("dow_fri", "dow", 0),
    ("tom_last2", "tom", 0), ("tom_first3", "tom", 0), ("mid_month", "mid", 0),
    ("opex_week", "opex", 0), ("opex_fri", "opex", 1), ("post_opex_week", "opex", 0),
    ("pre_holiday", "holiday", 1), ("post_holiday", "holiday", 1),
    ("fomc_day", "macro", 1), ("pre_fomc", "macro", 1), ("cpi_day", "macro", 1), ("nfp_day", "macro", 1),
    ("new_moon", "moon", 0), ("full_moon", "moon", 0), ("dst_monday", "dst", 1),
    ("halloween_on", "season", 0), ("halloween_off", "season", 0), ("santa", "season", 0), ("january", "season", 0),
    ("qtr_end_week", "qtr", 0), ("friday_13", "f13", 1),
    ("r1_up", "r1", 0), ("r1_dn", "r1", 0), ("z1_gt1", "r1", 0), ("z1_lt1", "r1", 0), ("z1_gt2", "r1", 1),
    ("z1_lt2", "r1", 1), ("r3_top", "r3", 0), ("r3_bot", "r3", 0), ("r5_top", "r5", 0), ("r5_bot", "r5", 0),
    ("r20_top", "r20", 0), ("r20_bot", "r20", 0), ("streak_up3", "streak", 0), ("streak_dn3", "streak", 0),
    ("above_ma50", "ma50", 0), ("below_ma50", "ma50", 0), ("above_ma200", "ma200", 0), ("below_ma200", "ma200", 0),
    ("near_high", "high", 0), ("dd10", "high", 0), ("vol_hi", "volpct", 0), ("vol_lo", "volpct", 0),
    ("vol_expand", "volratio", 0), ("vol_compress", "volratio", 0), ("nr7", "range", 0), ("inside_day", "range", 0),
    ("close_top10", "closeloc", 0), ("close_bot10", "closeloc", 0), ("volu_surge", "volume", 0),
    ("volu_dry", "volume", 0),
    ("vix_hi", "vixlvl", 0), ("vix_lo", "vixlvl", 0), ("vix_jump", "vixchg", 0), ("vix_drop", "vixchg", 0),
    ("term_inverted", "term", 0), ("term_steep", "term", 0), ("dxy_jump", "dxy1", 0), ("dxy_drop", "dxy1", 0),
    ("dxy_trend_up", "dxy20", 0), ("dxy_trend_dn", "dxy20", 0), ("tnx_jump", "tnx", 0), ("tnx_drop", "tnx", 0),
    ("tlt5_top", "tlt", 0), ("tlt5_bot", "tlt", 0), ("hyg_drop", "hyg", 0), ("hyg_jump", "hyg", 0),
    ("hyg_lags_spy", "hyglag", 0), ("stockbond_corr_pos", "corr", 0), ("stockbond_corr_neg", "corr", 0),
    ("tech_beat1", "rel1", 0), ("tech_lag1", "rel1", 0), ("tech_beat20", "rel20", 0), ("tech_lag20", "rel20", 0),
]:
    COND[_n] = (_g, "18:00", bool(_r))
for _n, _g, _c in [("asia_up", "asia", "02:00"), ("asia_dn", "asia", "02:00"),
                   ("on_up", "on", "09:30"), ("on_dn", "on", "09:30"), ("on_big_up", "on", "09:30"),
                   ("on_big_dn", "on", "09:30"), ("eu_up", "eu", "09:30"), ("eu_dn", "eu", "09:30"),
                   ("on_range_hi", "onrange", "09:30"), ("on_volu_hi", "onvol", "09:30"),
                   ("am_up", "am", "12:00"), ("am_dn", "am", "12:00"), ("day_up", "dayret", "15:00"),
                   ("day_dn", "dayret", "15:00")]:
    COND[_n] = (_g, _c, False)


# Share of NYSE sessions on which each condition is true (MNQX/ESX mean, 2010-06..2025-08), measured BEFORE freezing
# from the conditions alone - no returns or P&L. Used only to keep hopelessly rare pairs out of the grammar: a pair
# needs both conditions true on >= 10% of days and an expected joint rate (product) >= 3% (~55+ sessions per market
# in round 1), otherwise it could never reach the 100-trade floor.
FREQ = {"dow_mon": 0.187, "dow_tue": 0.206, "dow_wed": 0.205, "dow_thu": 0.201, "dow_fri": 0.201, "tom_last2": 0.095, 
        "tom_first3": 0.143, "mid_month": 0.236, "opex_week": 0.234, "opex_fri": 0.047, "post_opex_week": 0.227, 
        "pre_holiday": 0.037, "post_holiday": 0.037, "fomc_day": 0.032, "cpi_day": 0.047, "nfp_day": 0.047, 
        "pre_fomc": 0.032, "new_moon": 0.136, "full_moon": 0.134, "dst_monday": 0.008, "halloween_on": 0.484, 
        "halloween_off": 0.516, "santa": 0.043, "january": 0.079, "qtr_end_week": 0.079, "friday_13": 0.007, 
        "r1_up": 0.548, "r1_dn": 0.447, "z1_gt1": 0.166, "z1_lt1": 0.14, "z1_gt2": 0.03, "z1_lt2": 0.044, 
        "r3_top": 0.188, "r3_bot": 0.195, "r5_top": 0.189, "r5_bot": 0.202, "r20_top": 0.185, "r20_bot": 0.206, 
        "streak_up3": 0.294, "streak_dn3": 0.187, "above_ma50": 0.705, "below_ma50": 0.282, "above_ma200": 0.781, 
        "below_ma200": 0.168, "near_high": 0.353, "dd10": 0.147, "vol_hi": 0.194, "vol_lo": 0.255, 
        "vol_expand": 0.108, "vol_compress": 0.279, "nr7": 0.154, "inside_day": 0.122, "close_top10": 0.191, 
        "close_bot10": 0.089, "volu_surge": 0.081, "volu_dry": 0.077, "vix_hi": 0.183, "vix_lo": 0.294, 
        "vix_jump": 0.069, "vix_drop": 0.048, "term_inverted": 0.076, "term_steep": 0.29, "dxy_jump": 0.069, 
        "dxy_drop": 0.065, "dxy_trend_up": 0.517, "dxy_trend_dn": 0.48, "tnx_jump": 0.066, "tnx_drop": 0.061, 
        "tlt5_top": 0.2, "tlt5_bot": 0.199, "hyg_drop": 0.062, "hyg_jump": 0.063, "hyg_lags_spy": 0.192, 
        "stockbond_corr_pos": 0.211, "stockbond_corr_neg": 0.789, "tech_beat1": 0.071, "tech_lag1": 0.07, 
        "tech_beat20": 0.207, "tech_lag20": 0.2, "asia_up": 0.16, "asia_dn": 0.125, "on_up": 0.18, "on_dn": 0.141, 
        "on_big_up": 0.039, "on_big_dn": 0.047, "eu_up": 0.247, "eu_dn": 0.206, "on_range_hi": 0.317, 
        "on_volu_hi": 0.105, "am_up": 0.193, "am_dn": 0.176, "day_up": 0.252, "day_dn": 0.208}
PAIR_MIN_FREQ, PAIR_MIN_JOINT = 0.10, 0.03


def _valid_windows(conds) -> list[str]:
    need = max(_SM[COND[c][1]] for c in conds)
    return [w for w, (a, _) in WINDOWS.items() if _SM[a] >= need]


def grammar() -> tuple[list[dict], list[dict]]:
    names = list(COND)
    singles = [{"conds": [c], "window": w, "dir": d} for c in names for w in _valid_windows([c]) for d in ("long", "short")]
    common = [c for c in names if not COND[c][2] and FREQ[c] >= PAIR_MIN_FREQ]
    pairs = [{"conds": [a, b], "window": w, "dir": d} for a, b in itertools.combinations(common, 2)
             if COND[a][0] != COND[b][0] and FREQ[a] * FREQ[b] >= PAIR_MIN_JOINT
             for w in _valid_windows([a, b]) for d in ("long", "short")]
    return singles, pairs


def generate(seed: int = SEED) -> list[dict]:
    """The 1500 rules: 500 single-condition + 1000 two-condition rules, drawn without replacement, fixed seed."""
    singles, pairs = grammar()
    rng = np.random.default_rng(seed)
    a = np.sort(rng.choice(len(singles), N_SINGLE, replace=False))
    b = np.sort(rng.choice(len(pairs), N_PAIR, replace=False))
    rules = [singles[i] for i in a] + [pairs[j] for j in b]
    return [{"id": k, **r} for k, r in enumerate(rules)]


# ------------------------------------------------------------------ features
def _naive(s: pd.Series) -> pd.Series:
    s = s.dropna().sort_index()
    idx = s.index.tz_localize(None) if s.index.tz is not None else s.index
    return pd.Series(s.to_numpy(dtype=float), index=pd.DatetimeIndex(idx).normalize())


def _prank(s: pd.Series, n: int = 252, minp: int = 126) -> pd.Series:
    """Rank of each value among the previous n values (0..1), using only that row and earlier rows. NaN-aware: needs
    a finite value and >= minp finite previous values (review fix: NaNs no longer count in the denominator)."""
    def f(w):
        last, prev = w[-1], w[:-1]
        prev = prev[np.isfinite(prev)]
        return (prev < last).mean() if np.isfinite(last) and len(prev) >= minp else np.nan
    return s.rolling(n + 1, min_periods=1).apply(f, raw=True)


def _real_lr(d: pd.DataFrame) -> pd.Series:
    """Daily log return of the REAL traded price. Stored futures series are difference back-adjusted (close = real +
    adj), so close.diff() is the exact point move but log(close) returns are compressed in early years (review fix:
    NQ 2010 ~0.35x). Real price = close - adj; synthetic / external frames without `adj` use adj = 0."""
    c = d["close"]
    px = c - (d["adj"] if "adj" in d else 0.0)
    return np.log1p(c.diff() / px.shift(1))


def _z(x: pd.Series, n: int = 60) -> pd.Series:
    return x / x.rolling(n, min_periods=n // 2).std().shift(1)


def _asof(s: pd.Series, D) -> np.ndarray:
    return asof_before(s, D).to_numpy()


def _moon_phase(D: pd.DatetimeIndex) -> np.ndarray:
    ref = pd.Timestamp("2000-01-06 18:14")                        # a new moon (UTC); mean synodic month
    return (((D + pd.Timedelta(hours=12)) - ref) / pd.Timedelta(days=1) / 29.530588853) % 1.0


def _third_friday(D: pd.DatetimeIndex) -> pd.DatetimeIndex:
    first = D.to_period("M").to_timestamp()
    return first + pd.to_timedelta((4 - first.dayofweek) % 7 + 14, unit="D")


def _dst_sunday(year: int, month: int, nth: int) -> pd.Timestamp:
    first = pd.Timestamp(year=year, month=month, day=1)
    return first + pd.Timedelta(days=(6 - first.dayofweek) % 7 + 7 * (nth - 1))


# SCHEDULED NYSE holidays only for calendar features: the Hurricane Sandy closures (2012-10-29/30) were announced the
# day before, so they must not shape "days before a holiday" or "days left in the month" (review fix). The mourning days
# (2018-12-05, 2025-01-09) were announced days ahead and stay.
_HOL_SCHED = nyse_holidays().difference(NYSE_SPECIAL_CLOSURES[:2]).values.astype("datetime64[D]")


def calendar_features(D: pd.DatetimeIndex) -> dict:
    D = pd.DatetimeIndex(D).normalize()
    f = {f"dow_{n}": np.asarray(D.dayofweek == k) for k, n in enumerate(("mon", "tue", "wed", "thu", "fri"))}
    d64 = D.values.astype("datetime64[D]")
    end = (D + pd.offsets.MonthEnd(0) + pd.Timedelta(days=1)).values.astype("datetime64[D]")
    left = np.busday_count(d64, end, holidays=_HOL_SCHED)          # NYSE days left in the month, incl. D
    ms = D.to_period("M").to_timestamp().values.astype("datetime64[D]")
    nth = np.busday_count(ms, d64 + 1, holidays=_HOL_SCHED)       # NYSE day number within the month
    f.update(tom_last2=left <= 2, tom_first3=nth <= 3, mid_month=np.asarray((D.day >= 10) & (D.day <= 16)))
    tf = _third_friday(D)
    f.update(opex_week=np.asarray((D >= tf - pd.Timedelta(days=4)) & (D <= tf)), opex_fri=np.asarray(D == tf),
             post_opex_week=np.asarray((D >= tf + pd.Timedelta(days=3)) & (D <= tf + pd.Timedelta(days=7))))
    nxt = np.busday_offset(d64, 1, roll="forward")                # next weekday / previous weekday
    prv = np.busday_offset(d64, -1, roll="backward")
    f.update(pre_holiday=~np.is_busday(nxt, holidays=_HOL_SCHED), post_holiday=~np.is_busday(prv, holidays=_HOL_SCHED))
    cal = load_calendar()
    nxt_open = np.busday_offset(d64, 1, roll="forward", holidays=_HOL_SCHED)
    f.update(fomc_day=np.asarray(D.isin(cal["fomc"])), cpi_day=np.asarray(D.isin(cal["cpi"])),
             nfp_day=np.asarray(D.isin(cal["nfp"])),
             pre_fomc=np.asarray(pd.DatetimeIndex(nxt_open).isin(cal["fomc"])))
    ph = _moon_phase(D)
    w = 2.0 / 29.530588853
    f.update(new_moon=np.asarray((ph <= w) | (ph >= 1 - w)), full_moon=np.asarray(np.abs(ph - 0.5) <= w))
    dst = {_dst_sunday(y, 3, 2) for y in range(D.year.min(), D.year.max() + 1)} | \
          {_dst_sunday(y, 11, 1) for y in range(D.year.min(), D.year.max() + 1)}
    f["dst_monday"] = np.asarray((D.dayofweek == 0) & (D - pd.Timedelta(days=1)).isin(list(dst)))
    m = D.month
    f.update(halloween_on=np.asarray(m.isin([11, 12, 1, 2, 3, 4])), halloween_off=np.asarray(~m.isin([11, 12, 1, 2, 3, 4])),
             santa=np.asarray((m == 12) & (D.day >= 15)), january=np.asarray(m == 1),
             qtr_end_week=np.asarray(m.isin([3, 6, 9, 12])) & (left <= 5),
             friday_13=np.asarray((D.dayofweek == 4) & (D.day == 13)))
    return f


def own_features(days: Days, d1: pd.DataFrame) -> dict:
    D = pd.DatetimeIndex(days.days)
    d = d1.copy()
    d.index = pd.DatetimeIndex(d.index.tz_localize(None) if d.index.tz is not None else d.index).normalize()
    c, h, l, v = d["close"], d["high"], d["low"], d["volume"]
    px = c - (d["adj"] if "adj" in d else 0.0)                     # real traded price (see _real_lr)
    lr = _real_lr(d)
    z1 = lr / lr.rolling(20, min_periods=20).std().shift(1)
    a = lambda s: _asof(s, D)
    f = {"r1_up": a(lr) > 0, "r1_dn": a(lr) < 0, "z1_gt1": a(z1) > 1, "z1_lt1": a(z1) < -1, "z1_gt2": a(z1) > 2,
         "z1_lt2": a(z1) < -2}
    for n in (3, 5, 20):
        r = a(_prank(lr.rolling(n).sum()))
        f[f"r{n}_top"], f[f"r{n}_bot"] = r >= 0.8, r <= 0.2
    sgn = np.sign(lr)
    run = sgn.groupby((sgn != sgn.shift()).cumsum()).cumcount() + 1
    f["streak_up3"], f["streak_dn3"] = a(run.where(sgn > 0)) >= 3, a(run.where(sgn < 0)) >= 3
    for n in (50, 200):
        rel = a(c / c.rolling(n, min_periods=n).mean())
        f[f"above_ma{n}"], f[f"below_ma{n}"] = rel > 1, rel < 1
    dd = a((c - c.rolling(252, min_periods=126).max()) / px)       # drawdown from the 1-year high, real-price terms
    f["near_high"], f["dd10"] = dd >= -0.01, dd <= -0.10
    pct = a(_prank(lr.rolling(20, min_periods=20).std(), 250, 60))  # volatility rank vs its past year (real returns)
    f["vol_hi"], f["vol_lo"] = pct >= 0.8, pct <= 0.2
    vr = a(lr.rolling(5).std() / lr.rolling(60, min_periods=60).std())
    f["vol_expand"], f["vol_compress"] = vr > 1.5, vr < 0.6
    rng = h - l
    rmin = rng.rolling(7, min_periods=7).min()
    f["nr7"] = a((rng <= rmin).astype(float).where(rmin.notna())) == 1
    f["inside_day"] = a(((h <= h.shift(1)) & (l >= l.shift(1))).astype(float).where(h.shift(1).notna())) == 1
    loc = a((c - l) / rng.where(rng > 0))
    f["close_top10"], f["close_bot10"] = loc >= 0.9, loc <= 0.1
    vv = a(v / v.shift(1).rolling(20, min_periods=20).mean())
    f["volu_surge"], f["volu_dry"] = vv > 1.5, vv < 0.6
    return f


def ext_features(D: pd.DatetimeIndex, ext: dict) -> dict:
    x = {k: _naive(ext[k]["close"]) for k in EXT}
    dl = {k: np.log(s).diff() for k, s in x.items()}
    a = lambda s: _asof(s, D)
    f = {}
    vp = a(_prank(x["VIX"]))
    f["vix_hi"], f["vix_lo"] = vp >= 0.8, vp <= 0.2
    vz = a(_z(dl["VIX"]))
    f["vix_jump"], f["vix_drop"] = vz > 1.5, vz < -1.5
    tr = a((x["VIX"] / x["VIX3M"]).dropna())
    f["term_inverted"], f["term_steep"] = tr > 1.0, tr < 0.85
    dz = a(_z(dl["DXY"]))
    f["dxy_jump"], f["dxy_drop"] = dz > 1.5, dz < -1.5
    dt = a(np.log(x["DXY"]).diff(20))
    f["dxy_trend_up"], f["dxy_trend_dn"] = dt > 0, dt < 0
    tz = a(_z(x["TNX"].diff()))
    f["tnx_jump"], f["tnx_drop"] = tz > 1.5, tz < -1.5
    tp = a(_prank(np.log(x["TLT"]).diff(5)))
    f["tlt5_top"], f["tlt5_bot"] = tp >= 0.8, tp <= 0.2
    hz = a(_z(dl["HYG"]))
    f["hyg_drop"], f["hyg_jump"] = hz < -1.5, hz > 1.5
    spread = (np.log(x["HYG"]).diff(5) - np.log(x["SPY"]).diff(5)).dropna()
    f["hyg_lags_spy"] = a(spread / spread.rolling(60, min_periods=30).std().shift(1)) < -1
    j = pd.concat({"s": dl["SPY"], "t": dl["TLT"]}, axis=1).dropna()
    cr = a(j["s"].rolling(60, min_periods=40).corr(j["t"]))
    f["stockbond_corr_pos"], f["stockbond_corr_neg"] = cr > 0, cr < 0
    fut = {k: _naive(_real_lr(ext[k])) for k in ("FUT_NQ", "FUT_ES")}   # real (not back-adjusted) returns
    rel = pd.concat({"n": fut["FUT_NQ"], "e": fut["FUT_ES"]}, axis=1).dropna()
    r1 = rel["n"] - rel["e"]
    rz = a(_z(r1))
    f["tech_beat1"], f["tech_lag1"] = rz > 1.5, rz < -1.5
    rp = a(_prank(r1.rolling(20).sum()))
    f["tech_beat20"], f["tech_lag20"] = rp >= 0.8, rp <= 0.2
    return f


def intraday_features(days: Days) -> dict:
    sp = (days.sigma * days.prev_settle).to_numpy()
    o18, o02, o930 = days.open_at("18:00"), days.open_at("02:00"), days.open_at("09:30")
    z = lambda move, k=1.0: move / (sp * k)
    on = z(days.close_before("09:30") - o18)
    asia = z(days.close_before("02:00") - o18)
    eu = z(days.close_before("09:30") - o02)
    am = z(days.close_before("12:00") - o930)
    dy = z(days.close_before("15:00") - o930)
    hi, lo = days.range_between("18:00", "09:30")
    a, b = days.pos("18:00"), days.idx.searchsorted(days.ts("09:30"), side="left")
    cv = np.r_[0.0, np.cumsum(days.v)]
    ovol = np.where((a >= 0) & (b > a), cv[np.clip(b, 0, None)] - cv[np.clip(a, 0, None)], np.nan)
    ov = pd.Series(ovol)
    ovr = (ov / ov.shift(1).rolling(20, min_periods=20).mean()).to_numpy()   # vs the 20 PREVIOUS overnights
    return {"asia_up": asia > 0.3, "asia_dn": asia < -0.3, "on_up": on > 0.5, "on_dn": on < -0.5,
            "on_big_up": on > 1.0, "on_big_dn": on < -1.0, "eu_up": eu > 0.3, "eu_dn": eu < -0.3,
            "on_range_hi": z(hi - lo) > 1.0, "on_volu_hi": ovr > 1.5, "am_up": am > 0.5, "am_dn": am < -0.5,
            "day_up": dy > 0.5, "day_dn": dy < -0.5}


_CACHE: OrderedDict = OrderedDict()


def features(days: Days, d1: pd.DataFrame, ext: dict) -> dict:
    """All condition arrays (aligned with days.days), cached per data object (the audit reuses each context)."""
    key = (id(days), id(d1), tuple(id(ext.get(k)) for k in EXT))
    if key in _CACHE:
        _CACHE.move_to_end(key)
        return _CACHE[key][1]
    D = pd.DatetimeIndex(days.days)
    f = {**calendar_features(D), **own_features(days, d1), **ext_features(D, ext), **intraday_features(days)}
    f = {k: np.asarray(v, dtype=bool) for k, v in f.items()}         # NaN comparisons are already False
    f["_nyse"] = np.asarray(nyse_open(D), dtype=bool)
    _CACHE[key] = ((days, d1, ext), f)
    while len(_CACHE) > 6:
        _CACHE.popitem(last=False)
    return f


def mask(rule: dict, f: dict) -> np.ndarray:
    m = f["_nyse"].copy()
    for c in rule["conds"]:
        m &= f[c]
    return m


def signals(days: Days, d1: pd.DataFrame, ext: dict, rule: dict) -> pd.DataFrame:
    f = features(days, d1, ext)
    a, b = WINDOWS[rule["window"]]
    m = mask(rule, f) & (days.pos(a) >= 0)             # entry bar must exist within 5 min of the window start
    t_in = days.ts(a)
    t_out = days.ts(b) if b else None
    d = 1 if rule["dir"] == "long" else -1
    rows = []
    for i in np.flatnonzero(m):
        if pd.isna(t_in[i]) or (t_out is not None and pd.isna(t_out[i])):
            continue
        rows.append({"time": t_in[i], "direction": d, "entry": "market", "stop": -FAR * d, "target": FAR * d,
                     "exit_time": t_out[i] if t_out is not None else pd.NaT})
    return frame(rows)


def window_signals(days: Days, window: str) -> pd.DataFrame:
    """LONG on every NYSE session in this window: the per-session table every rule is a subset of."""
    a, b = WINDOWS[window]
    t_in = days.ts(a)
    t_out = days.ts(b) if b else None
    D = pd.DatetimeIndex(days.days)
    ok = nyse_open(D) & (days.pos(a) >= 0)             # same entry-bar rule as signals()
    rows = [{"time": t_in[i], "direction": 1, "entry": "market", "stop": -FAR, "target": FAR,
             "exit_time": t_out[i] if t_out is not None else pd.NaT}
            for i in range(len(D)) if ok[i] and not pd.isna(t_in[i]) and (t_out is None or not pd.isna(t_out[i]))]
    return frame(rows)

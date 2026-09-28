"""Batch 8 (2026-09-28): month-end REBALANCING FLOW - a forced trade with a known calendar.

Who pays us: pension funds, balanced (60/40) and target-date funds hold fixed stock/bond weights and rebalance on a
calendar, mostly in the last days of each month. When stocks beat bonds during the month they are overweight stocks
and must SELL stocks; when stocks lagged they must BUY. They trade for policy reasons, not on price, so the flow is
predictable and the price pressure is paid to whoever takes the other side (Harvey, Mazzoleni & Melone 2025, 'The
Unintended Consequences of Rebalancing', NBER w33554: a 1-sd signal moves next-day stock-minus-Treasury returns by
~17 bp; front-running Sharpe ~1.1 in 1997-2023, predictability concentrated in the last ~4-5 days of the month).
Lucid has no Treasury futures, so only the STOCK side can be traded here - expect a weaker effect than the paper's.
Decisions use only daily closes of days BEFORE the session (asof_before) and the NYSE holiday calendar (published
in advance). Pre-freeze review (2026-09-28): NYSE-closed CME sessions skipped, reversal checked before the window,
stale/gappy external data refused.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from pandas.tseries.holiday import (AbstractHolidayCalendar, GoodFriday, Holiday, USLaborDay, USMartinLutherKingJr,
                                    USMemorialDay, USPresidentsDay, USThanksgivingDay, nearest_workday,
                                    sunday_to_monday)

from .common import Days, asof_before, frame

FAR = 1e9
W_EQ = 0.6            # target stock weight of the reference mix (60/40, the paper's benchmark)
MAX_STALE_DAYS = 7    # the latest close used must be at most this many calendar days before the session


class _NYSEHolidays(AbstractHolidayCalendar):
    """NYSE full-day closures (rules as published; Saturday holidays close the Friday before, except New Year)."""
    rules = [
        Holiday("NewYearsDay", month=1, day=1, observance=sunday_to_monday),
        USMartinLutherKingJr, USPresidentsDay, GoodFriday, USMemorialDay,
        Holiday("Juneteenth", month=6, day=19, start_date="2022-01-01", observance=nearest_workday),
        Holiday("IndependenceDay", month=7, day=4, observance=nearest_workday),
        USLaborDay, USThanksgivingDay,
        Holiday("Christmas", month=12, day=25, observance=nearest_workday),
    ]


NYSE_SPECIAL_CLOSURES = pd.DatetimeIndex(["2012-10-29", "2012-10-30",      # Hurricane Sandy
                                          "2018-12-05", "2025-01-09"])     # national days of mourning (Bush, Carter)


def nyse_holidays(start="2000-01-01", end="2030-12-31") -> pd.DatetimeIndex:
    return _NYSEHolidays().holidays(start, end).union(NYSE_SPECIAL_CLOSURES)


_HOL = nyse_holidays().values.astype("datetime64[D]")


def nyse_open(dates: pd.DatetimeIndex) -> np.ndarray:
    """True on NYSE full trading days (weekday, not a holiday). Calendar only - no market data."""
    d = pd.DatetimeIndex(dates).normalize().values.astype("datetime64[D]")
    return np.is_busday(d, holidays=_HOL)


def nyse_days_left(dates: pd.DatetimeIndex) -> np.ndarray:
    """NYSE trading days from each date to the end of its calendar month, inclusive (1 = the month's last one)."""
    d = pd.DatetimeIndex(dates).normalize()
    end = d + pd.offsets.MonthEnd(0) + pd.Timedelta(days=1)
    return np.busday_count(d.values.astype("datetime64[D]"), end.values.astype("datetime64[D]"), holidays=_HOL)


def _naive(s: pd.Series) -> pd.Series:
    s = s.dropna().sort_index()
    idx = s.index.tz_localize(None) if s.index.tz is not None else s.index
    return pd.Series(s.to_numpy(dtype=float), index=pd.DatetimeIndex(idx).normalize())


def mix_deviation(eq: pd.Series, bd: pd.Series) -> pd.Series:
    """For each close date c: stock weight of a 60/40 mix rebalanced at the previous month's last close, minus 0.6.
    > 0 means stocks outperformed bonds since the last month-end (the mix is overweight stocks -> must sell).
    NaN when the previous calendar month has no close in the data (no valid anchor)."""
    df = pd.concat({"e": _naive(eq), "b": _naive(bd)}, axis=1).dropna()
    if df.empty:
        return pd.Series(dtype=float)
    per = df.index.to_period("M")
    last = df.groupby(per).last()                                 # each month's last close (known after that month)
    anchor = last.shift(1)
    ok = pd.Series(last.index, index=last.index).shift(1) == last.index - 1   # anchor from the month just before
    anchor.loc[~ok.to_numpy()] = np.nan
    anchor = anchor.reindex(per)
    re = df["e"].to_numpy() / anchor["e"].to_numpy() - 1
    rb = df["b"].to_numpy() / anchor["b"].to_numpy() - 1
    w = W_EQ * (1 + re) / (W_EQ * (1 + re) + (1 - W_EQ) * (1 + rb))
    return pd.Series(w - W_EQ, index=df.index)


class MonthEndRebalance:
    """Month-end rebalancing flow (Harvey, Mazzoleni & Melone 2025). Hypothesis: in the last days of a month,
    fixed-weight funds sell stocks after stocks beat bonds that month and buy after stocks lagged; the price pressure
    pays the other side. So in the last `window` NYSE trading days of the month, holding the equity-index future
    AGAINST the month's stock-minus-bond performance (short after stocks outperformed, long after they lagged) earns
    more than holding on random days or in a random direction. Counter-view: the effect is published (2025) and may
    be arbitraged; the stock side alone is noisier than the paper's stock-minus-bond trade; month-end is also when
    other flows (window dressing, turn-of-month buying) hit.
    Signal: dev = stock weight of a 60/40 SPY/IEF mix (dividend-adjusted, rebalanced at the previous month's last
    close) minus 0.6, from the latest close BEFORE the session (no trade if that close is > 7 days old or the
    previous month has no close). Only sessions that are NYSE trading days (CME holiday sessions have no cash close
    and no rebalancing). Rules: |dev| >= min_dev, then: reversal = yes and the session is the FIRST NYSE session of
    a new month -> direction = +sign(dev of the finished month) (the pressure unwinds once rebalancing is done);
    otherwise, session among the last `window` NYSE days of its month -> direction = -sign(dev). Market order at the
    18:00 reopen, held to the 16:44 Lucid flat (no stop; the Lucid daily loss limit applies in every simulated eval).
    Ablations: sig = none -> always long on the same days (keeps the min_dev filter: no flow direction);
    window = 23 -> the window signal on every NYSE day of the month (no month-end timing)."""
    name = "month_end_rebalance"
    GRID = {"window": [3, 5], "min_dev": [0.0, 0.005], "reversal": ["no", "yes"]}

    @staticmethod
    def signals(days: Days, eq: pd.DataFrame, bd: pd.DataFrame, window=5, min_dev=0.0, reversal="no", sig="6040"):
        D = pd.DatetimeIndex(days.days)
        dev_s = mix_deviation(eq["close"], bd["close"]).dropna()   # dev and its source date from the SAME rows
        dev = asof_before(dev_s, D).to_numpy()
        src = asof_before(pd.Series(dev_s.index.values.astype("datetime64[ns]").astype("int64"), index=dev_s.index,
                                    dtype=float), D).to_numpy()
        age = (D.values.astype("datetime64[ns]").astype("int64") - src) / 86_400e9      # days since the close used
        cash = nyse_open(D)
        left = nyse_days_left(D)
        mon = D.to_period("M")
        first = np.zeros(len(D), bool)
        prev = None
        for i in range(len(D)):                                   # first NYSE session of a new month (past sessions only)
            if cash[i]:
                first[i] = prev is not None and mon[i] != prev
                prev = mon[i]
        t_in = days.ts("18:00")
        rows = []
        for i in range(len(D)):
            if not cash[i] or pd.isna(t_in[i]) or not np.isfinite(dev[i]) or not (age[i] <= MAX_STALE_DAYS):
                continue
            s = 1.0 if sig == "none" else float(np.sign(dev[i]))
            if abs(dev[i]) < min_dev or s == 0:
                continue
            if reversal == "yes" and first[i]:
                d = 1 if sig == "none" else int(s)
            elif left[i] <= window:
                d = 1 if sig == "none" else int(-s)
            else:
                continue
            rows.append({"time": t_in[i], "direction": d, "entry": "market", "stop": -FAR * d, "target": FAR * d,
                         "exit_time": pd.NaT})
        return frame(rows)

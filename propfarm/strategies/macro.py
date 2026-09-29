"""Batch 9 (2026-09-28): MACRO ANNOUNCEMENT PREMIUM - risk that is paid for on scheduled news days.

Who pays us: investors demand compensation for holding stocks through the scheduled resolution of macro uncertainty.
Savor & Wilson (2013, JFQA): 1958-2009 US stock excess returns averaged ~11 bp on CPI / employment / FOMC days vs
~1 bp on other days, with most of the equity premium earned on those days. Lucca & Moench (2015, JF): the S&P 500
rose ~49 bp in the 24 hours BEFORE scheduled FOMC statements (1994-2011). Counter-view: both are published; the
pre-FOMC drift is reported to have faded after ~2015; 2022 CPI days were violent sell-offs.
Decisions use only the published release calendar (config/macro_calendar.yaml, known in advance) - no market data.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from .common import Days, frame
from .rebalance import nyse_open

FAR = 1e9
CALENDAR = Path(__file__).resolve().parents[2] / "config" / "macro_calendar.yaml"
PRE_NEWS = "08:25"                                   # 5 min before the 08:30 CPI / jobs releases
# FOMC statement times (published in advance): 12:30 on the 2011-2012 press-conference days, 14:15 on other meetings
# to 2012, 14:00 from 2013 -> exit 5 minutes before (14:10 is also before a 14:15 statement; 13:55 before 14:00).
FOMC_1230 = pd.DatetimeIndex(["2011-04-27", "2011-06-22", "2011-11-02", "2012-01-25", "2012-04-25", "2012-06-20",
                              "2012-09-13", "2012-12-12"])
PRE_EVERY = "12:25"                                  # the 'every' ablation: one fixed clock, no calendar


def fomc_pre_clock(d: pd.Timestamp) -> str:
    return "12:25" if d in FOMC_1230 else ("14:10" if d.year <= 2012 else "13:55")


def load_calendar(path: Path = CALENDAR) -> dict:
    y = yaml.safe_load(Path(path).read_text())
    out = {k: pd.DatetimeIndex(pd.to_datetime([str(x) for x in y[k]])) for k in ("cpi", "nfp", "fomc")}
    out["covers_through"] = pd.Timestamp(str(y["covers_through"]))
    return out


def calendar_hash(before: str, path: Path = CALENDAR) -> str:
    """Hash of the calendar restricted to dates before `before` (the research period): frozen into the family spec,
    so extending the list forward (for a later vault look) keeps the spec, but editing a past date does not."""
    c = load_calendar(path)
    body = {k: [str(d.date()) for d in c[k] if d < pd.Timestamp(before)] for k in ("cpi", "nfp", "fomc")}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:16]


class MacroAnnouncement:
    """Macro announcement premium (Savor & Wilson 2013; Lucca & Moench 2015). Hypothesis: holding the equity-index
    future LONG through a Lucid session that contains a scheduled CPI, Employment Situation (jobs report) or FOMC
    statement earns more than holding it on a random session (day_shuffle null) - investors are paid for bearing the
    announcement risk. Rules: session is an NYSE trading day and its date is in the chosen event set -> market buy at
    the 18:00 reopen (the evening before the release). exit = flat: hold to the 16:44 Lucid flat (the announcement-day
    return, Savor & Wilson) | pre: sell 5 minutes before the first chosen release of the day (08:25 for CPI/jobs; for
    FOMC 12:25 on the 2011-12 press-conference days, 14:10 on other meetings to 2012, 13:55 from 2013) - the
    pre-announcement drift (Lucca & Moench). No stop (the Lucid daily loss limit applies in every simulated eval).
    events = fomc | cpi_nfp | all. Ablation: events = every -> every NYSE session with a calendar-free exit (flat, or
    12:25 for pre): no announcement timing, the plain drift. Releases on NYSE holidays (Good Friday jobs reports) are
    not traded. Refuses to run on sessions after the calendar's covers_through date."""
    name = "macro_announcement"
    GRID = {"events": ["fomc", "cpi_nfp", "all"], "exit": ["flat", "pre"]}

    @staticmethod
    def signals(days: Days, events="all", exit="flat", calendar: dict | None = None):
        cal = calendar or load_calendar()
        D = pd.DatetimeIndex(days.days)
        if len(D) and D.max() > cal["covers_through"]:
            raise ValueError(f"macro calendar covers through {cal['covers_through'].date()}, data runs to "
                             f"{D.max().date()}: extend config/macro_calendar.yaml first")
        news = D.isin(cal["cpi"].union(cal["nfp"]))
        fomc = D.isin(cal["fomc"])
        pick = {"fomc": fomc, "cpi_nfp": news, "all": news | fomc, "every": np.ones(len(D), bool)}[events]
        cash = nyse_open(D)
        t_in = days.ts("18:00")
        clocks = {c: days.ts(c) for c in (PRE_NEWS, PRE_EVERY, "12:25", "14:10", "13:55")}
        rows = []
        for i in range(len(D)):
            if not (pick[i] and cash[i]) or pd.isna(t_in[i]):
                continue
            if exit == "pre":
                if events == "every":
                    c = PRE_EVERY
                elif news[i] and events != "fomc":
                    c = PRE_NEWS
                else:
                    c = fomc_pre_clock(D[i])
                t_out = clocks[c][i]
                if pd.isna(t_out):
                    continue
            else:
                t_out = pd.NaT
            rows.append({"time": t_in[i], "direction": 1, "entry": "market", "stop": -FAR, "target": FAR,
                         "exit_time": t_out})
        return frame(rows)

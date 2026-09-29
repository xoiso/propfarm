"""Batch 9 macro_announcement: calendar integrity, event sessions, exits, coverage refusal, frozen research calendar."""
import pandas as pd
import pytest
import yaml

from propfarm.lab.audit import audit, cutoffs
from propfarm.lab.registry import FAMILIES, Context
from propfarm.strategies import macro as MC
from propfarm.strategies.rebalance import nyse_open
from tests.synth import make


def _sessions(s):
    et = pd.DatetimeIndex(s.index).tz_convert("America/New_York")
    return (et + pd.Timedelta(hours=6)).normalize().tz_localize(None)


def test_calendar_is_complete_and_on_trading_days():
    c = MC.load_calendar()
    for k in ("cpi", "nfp"):
        d = c[k][(c[k] >= "2011-01-01") & (c[k] < "2025-01-01")]
        assert d.is_monotonic_increasing and d.to_period("M").nunique() == len(d) == 168     # one per month
    f = c["fomc"][(c["fomc"] >= "2011-01-01") & (c["fomc"] < "2025-01-01")]
    assert len(f) == 14 * 8 - 1                                                        # 2020: March cancelled
    off = sorted(str(x.date()) for k in ("cpi", "nfp", "fomc") for x in c[k][~nyse_open(c[k])])
    assert off == ["2010-04-02", "2012-04-06", "2015-04-03", "2017-04-14", "2020-04-10", "2021-04-02", "2023-04-07"]
    assert pd.Timestamp("2013-10-22") in c["nfp"] and pd.Timestamp("2013-10-30") in c["cpi"]   # shutdown-delayed


def test_event_sessions_entries_and_exits():
    m1, d1 = make(days=260, seed=2)                     # 2021-01 .. 2022-01
    ctx = Context(m1, d1)
    c = MC.load_calendar()
    fam = FAMILIES["macro_announcement"]
    s = fam.signals(ctx, {"events": "all", "exit": "flat"})
    sess = _sessions(s)
    et = pd.DatetimeIndex(s.index).tz_convert("America/New_York")
    assert ((et.hour == 18) & (et.minute == 0)).all() and (s["direction"] == 1).all() and s["exit_time"].isna().all()
    allev = c["cpi"].union(c["nfp"]).union(c["fomc"])
    assert set(sess) <= set(allev) and pd.Timestamp("2021-01-27") in sess and pd.Timestamp("2021-01-13") in sess
    p = fam.signals(ctx, {"events": "all", "exit": "pre"})
    x = pd.Series(pd.DatetimeIndex(p["exit_time"]).tz_convert("America/New_York").strftime("%H:%M"), index=_sessions(p))
    assert x[pd.Timestamp("2021-01-13")] == "08:25" and x[pd.Timestamp("2021-01-08")] == "08:25"   # CPI, jobs
    assert x[pd.Timestamp("2021-01-27")] == "13:55"                                                 # FOMC only (2013+)
    f = fam.signals(ctx, {"events": "fomc", "exit": "pre"})
    assert set(_sessions(f)) <= set(c["fomc"]) and (pd.DatetimeIndex(f["exit_time"]).tz_convert("America/New_York").strftime("%H:%M") == "13:55").all()
    e = fam.signals(ctx, {"events": "every", "exit": "pre"})
    assert (pd.DatetimeIndex(e["exit_time"]).tz_convert("America/New_York").strftime("%H:%M") == "12:25").all()
    n = fam.signals(ctx, {"events": "cpi_nfp", "exit": "flat"})
    assert set(_sessions(n)) <= set(c["cpi"].union(c["nfp"])) and not set(_sessions(n)) & (set(c["fomc"]) - set(c["cpi"]))
    every = fam.signals(ctx, {"events": "every", "exit": "flat"})
    assert len(every) > 3 * len(s)


def test_shared_cpi_fomc_day_and_old_statement_times():
    assert [MC.fomc_pre_clock(pd.Timestamp(d)) for d in ("2011-06-22", "2011-08-09", "2012-12-12", "2013-01-30",
                                                        "2024-06-12")] == ["12:25", "14:10", "12:25", "13:55", "13:55"]
    m1, d1 = make(days=40, start="2024-05-20", seed=3)             # 2024-06-12: CPI 08:30 AND FOMC 14:00
    ctx = Context(m1, d1)
    fam = FAMILIES["macro_announcement"]
    hm = lambda s: pd.Series(pd.DatetimeIndex(s["exit_time"]).tz_convert("America/New_York").strftime("%H:%M"),
                             index=_sessions(s))
    day = pd.Timestamp("2024-06-12")
    assert hm(fam.signals(ctx, {"events": "fomc", "exit": "pre"}))[day] == "13:55"
    assert hm(fam.signals(ctx, {"events": "all", "exit": "pre"}))[day] == "08:25"
    assert hm(fam.signals(ctx, {"events": "cpi_nfp", "exit": "pre"}))[day] == "08:25"


def test_refuses_sessions_beyond_the_calendar():
    m1, d1 = make(days=60, seed=1)
    cal = {**MC.load_calendar(), "covers_through": pd.Timestamp("2021-02-01")}
    with pytest.raises(ValueError, match="covers through"):
        MC.MacroAnnouncement.signals(Context(m1, d1).days, calendar=cal)


def test_research_calendar_is_frozen_but_extendable(tmp_path):
    y = yaml.safe_load(MC.CALENDAR.read_text())
    base = MC.calendar_hash("2025-09-01")
    ext = {**y, "covers_through": "2026-12-31", "cpi": list(y["cpi"]) + ["2026-10-14"]}
    p = tmp_path / "c.yaml"
    p.write_text(yaml.safe_dump(ext))
    assert MC.calendar_hash("2025-09-01", p) == base                      # adding future dates keeps the spec
    bad = {**y, "cpi": [d for d in y["cpi"] if str(d) != "2022-09-13"]}
    p.write_text(yaml.safe_dump(bad))
    assert MC.calendar_hash("2025-09-01", p) != base                      # editing the past does not
    assert base in FAMILIES["macro_announcement"].hypothesis


def test_family_meta_and_no_lookahead():
    f = FAMILIES["macro_announcement"]
    assert set(f.nulls) == {"day_shuffle", "random_direction"} and f.retired and len(f.variants()) == 6
    m1, d1 = make(days=200, seed=8)
    ctx = Context(m1, d1)
    cases = [(f, p) for p in f.variants()] + [(f, {**f.variants()[0], **ov}) for ov in f.ablations.values()]
    assert audit(cases, ctx, cutoffs(ctx, n_random=6, seed=8)) == []

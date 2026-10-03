# Overnight-hold study — protocol (frozen 2026-09-29 before any research-period overnight split was computed)

Status: EXPLORATION with a money decision, like the day-hold study. Not a lab family: an every-day long cannot beat a
random-day null by construction - it is a bet on the market's drift, not a timing edge. The question is whether the
drift is concentrated overnight (as published) and what that is worth inside Lucid's rules.

## Why (who pays)
The US equity premium has been earned almost entirely OVERNIGHT, close to open, for decades (Cliff, Cooper & Gulen
2008; Kelly & Clark 2011; Lou, Polk & Skouras 2019 JFE; Boyarchenko, Larsen & Whelan 2023 RFS "The Overnight Drift":
dealers who absorb end-of-day selling earn it back overnight). A long held 18:00 -> 09:25 inside one Lucid session
(allowed: Lucid's day ends 16:45, the session reopens 18:00) would keep the premium with less day-session noise.
Honest reopening note: the day-hold study (2026-09-27) closed the "drift harvest" direction ("no variants"). The owner
has since asked for testing to continue until something workable is proven; this is reopened ONCE, as a
literature-specified split (not a tuned variant), and disclosed here.

## Rules (fixed; no parameters searched), 1 micro, research engine and costs
- ON  (tested): long every NYSE session from the first bar within 5 min of 18:00 ET (evening before) to 09:25 ET.
- ID  (comparison): long 09:30 -> 16:44 (Lucid flat) every NYSE session.
- DAY (reference, measured before): long 18:00 -> 16:44.
Markets: NQ (MNQX as MNQ), ES (ESX as MES), RTY (RTYX as M2K, from 2017-07). Research period 2010-06..2025-08.

## Measures
Per rule and market: net $/day, Sharpe of daily P&L in PERCENT of the real price (the back-adjusted level is removed:
real price = close - adj), $ Sharpe, max drawdown, halves 2010-2017 / 2018-2025, by year, costs x1.5 stress.
Money (propfarm/farm/economics.funnel): bootstrap ON's own 2018-2025 days (pnl + overnight low) at 1, 2, 3 micros,
payout asap/cap; best EV per eval at the LIST fee ($192) and discounted ($115.40); also 2022 alone (bear year).

## Disclosure (seen before freezing)
The day-hold results (DAY: Sharpe 0.44, halves 0.62 / 0.52, EV +$246/eval discounted) and, from the rule-1213 vault
look, long MNQ overnight on all 252 vault sessions 2025-09..2026-08: +$8,682, +$34.45/trade, t 1.30. Nothing about the
research-period overnight vs day split.

## Decision (fixed now)
ON is a DRIFT-HARVEST CANDIDATE only if ALL hold: NQ percent-Sharpe >= 0.5 over 2010-2025 AND >= 0.3 in each half;
ON net > 0 on ES and on RTY; NQ ON Sharpe > NQ DAY Sharpe (the overnight split must actually help); best EV per eval
>= +$150 at the LIST fee (2018-2025 bootstrap, NQ or ES). A candidate goes to the owner as a DECISION - a bet that
the equity premium keeps being paid overnight, made cheaper by Lucid's capped losses - with the 2022 figure beside it.
Otherwise: closed for good, no variants.

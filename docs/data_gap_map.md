# Data coverage audit and DATA GAP MAP (2026-09-29)

Question this answers: have we exhausted the economically meaningful mechanisms, or only the ones our data can see?
"Raw" = exchange/market observations; "derived" = someone else's model output.

## 1. What we have

| data | range | resolution | coverage | raw/derived | quality notes |
|---|---|---|---|---|---|
| NQ -> MNQ spliced (MNQX) | 2010-06 .. 2026-08 | 1m OHLCV | front contract, difference back-adjusted | raw (Databento GLBX) | validated; real price = close - adj; vault from 2025-09 |
| ES (ESX) | 2010-06 .. 2025-08 | 1m OHLCV | front, back-adjusted | raw | decade-code bug fixed; no vault year |
| RTY (RTYX) | 2017-07 .. 2025-08 | 1m OHLCV | front, back-adjusted | raw | only 8 years (RTY on CME from 2017) |
| per-contract raw files | ES 2010-25, NQ 2010-19, MNQ 2019-25, RTY | 1m, every listed expiry + calendar spreads | term structure observable | raw | UNUSED so far |
| NQ top of book | 2010-06 .. 2026-08 | 1m bid/ask/sizes | NQ only (not MNQ, ES, RTY) | raw | used: spread cost check, imbalance pilot |
| NQ trades / aggressor flow | 2025-06 .. 2025-08 | tick -> 1m bars | 3 months, NQ only | raw | order-flow pilot (closed) |
| VIX, VIX3M, DXY, TNX, TLT, IEF, HYG, SPY | 1990s/2000s .. 2026-09 | daily | cross-asset state | raw (Yahoo) | adjusted closes for ETFs |
| SqueezeMetrics GEX, DIX | 2011-05 .. 2026-09 | daily | S&P 500 options only | DERIVED (vendor model) | published ~05:30 ET next day |
| macro calendar CPI/NFP/FOMC | 2010 .. 2025-09 | event dates/times | US only | raw (BLS, Fed) | no consensus/surprise values |
| Lucid rules, fees | current | - | LucidPro 50K | official help center | re-verified 2026-09-29 |

## 2. What each research category can test

| category | status of our coverage | tested? |
|---|---|---|
| intraday price patterns (ORB, momentum, reversal, VWAP, levels, sweeps) | WELL (15 yrs 1m, 3 markets) | yes: 26 families + 2,000 screened rules -> ~0 before costs |
| session structure, overnight vs day, open/close | WELL | yes: day_hold, overnight_hold, late-day momentum |
| calendar / event premia | WELL (dates), POOR (no surprise values) | yes: turn of month, month-end, macro days, OPEX, holidays |
| volatility (realized, implied level + term) | WELL | yes: G2/G2b/G3 (volatility is forecastable; does not convert into Lucid money) |
| liquidity provision / order flow | MEDIUM (NQ book 15 yrs, trades 3 months) | yes: signal real at 1 minute, smaller than costs |
| dealer hedging (options gamma) | POOR (vendor aggregate only) | yes, now properly: directional weak; volatility info redundant with free variables |
| cross-asset (rates, dollar, credit, bonds-stocks) | MEDIUM (daily only) | yes, as daily conditions in screen1500; intraday lead-lag NOT testable |
| futures term structure / basis (leverage demand) | MEDIUM (raw expiries in hand; need free T-bill rate + dividends) | NO |
| positioning (CFTC COT, sentiment) | NONE (free to get) | NO |
| breadth, sectors | NONE (free ETFs) | NO (only index-level) |
| strike-level options (OI walls, pinning, 0DTE) | NONE (paid, expensive) | NO |
| sub-second microstructure, cross-market lead-lag | NONE | NO - and not usable at our execution speed |

## 3. Missing data ranked by expected information value (and cost)

| rank | dataset | new mechanism it opens | information value | cost | verdict |
|---|---|---|---|---|---|
| 1 | T-bill rate (Yahoo ^IRX) + SPY dividends, with the per-contract files we own | futures richness vs financing = demand for leverage (crowding) | low-moderate: genuinely different mechanism, but slow (weekly/monthly) so it can only switch a day-hold drift bet on/off, which is exactly what just failed in G3 | $0 | free; worth one frozen test only if Iso wants to keep going |
| 2 | CFTC Commitments of Traders (cftc.gov) | hedger / speculator positioning pressure | low: weekly, weak evidence for equity indices, same carrier problem | $0 | free; lower priority than 1 |
| 3 | VIX9D, VVIX, SKEW (Yahoo) | very short-dated fear, tail pricing | low: G2b shows volatility information is already saturated by free variables | $0 | skip unless a candidate needs it |
| 4 | sector ETFs / breadth (Yahoo) | participation, rotation | low: daily index-level breadth effects are weak in the literature | $0 | skip |
| 5 | ES/RTY vault year 2025-09..2026-08 (Databento 1m) | none - validation only | zero until a candidate exists | a few $ of credit | buy only for a real candidate |
| 6 | ZN / GC / CL 1m (quotes $23 / $52 / $288, 2010-25) | intraday cross-market lead-lag | low: minute-level lead-lag among the most liquid futures is arbitraged in milliseconds; ZN not tradable on Lucid | above the $8.48 credit -> card | NOT justified |
| 7 | ES options open interest by strike (CME, Databento statistics schema) | independent gamma, strike pinning | low: ES options are a small share of S&P dealer positioning; aggregate gamma proved redundant (G2b) | unknown, likely small | NOT justified now |
| 8 | SPX/SPY option chains or 0DTE flow (OPRA, Cboe DataShop, vendors) | strike pinning, 0DTE hedging | moderate in theory, but far over the $25 budget and published 0DTE evidence points to dampened volatility, not direction | $$$ | NOT justified |
| 9 | economic surprise data (consensus vs actual) | information shocks | low: announcement days were not special for index futures in 2012-2025 | mostly paid | skip |

Hard data budget (owner): ~$8.48 credit + max $25 cash, $0 if nothing is justified. **Nothing above justifies a
purchase today. Planned spend: $0.**

## 4. The owner's final question
"Have we explored the economically meaningful mechanisms available to us, or only those visible in our dataset?"

For TRACK A (index futures, flat every day by 16:45, retail execution speed): the mechanisms that can plausibly pay a
trader under those constraints are risk premia (drift), forced flows (rebalancing, dealer hedging, index events),
liquidity provision, information/announcement premia, behavioural momentum/reversal, and risk timing. Each has been
tested with adequate data, several with two independent approaches. What is still unexplored is either unusable at
our speed (microstructure, lead-lag), expensive with a weak prior (strike-level options), or free but slow (basis,
positioning) and therefore only able to switch the drift bet on and off - the thing G3 just showed does not produce
stable gains. So this is closest to STOP CONDITION A: **no robust edge found in the tested opportunity set**, with
two free, low-prior checks left (rank 1 and 2) that are unlikely to change the conclusion.

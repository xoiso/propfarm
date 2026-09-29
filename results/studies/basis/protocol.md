# Futures basis = leverage demand (basis@v1) — frozen 2026-09-29 before the spot / rate data exist here

## Hypothesis (who pays us)
Hazelkorn, Moskowitz & Vasudevan (J. Finance 2023, "Beyond Basis Basics"): when investors demand leveraged index
exposure through futures, futures trade RICH to their cost-of-carry value; dealers supplying that exposure are paid a
premium, so a high basis NEGATIVELY predicts subsequent futures (and spot) returns (reported premium ~5-6% a year,
across many index futures). Mechanism is new to us (no earlier family used futures-vs-spot pricing).
For Lucid it can only switch the day-hold drift bet (long 1 MNQ / MES from the 18:00 reopen to the 16:44 flat)
between long and flat; a return-predicting signal is different from the rejected risk filter (gamma_risk G3).

## Data (all free; fetched on the owner's PC by scripts/fetch_basis_inputs.py, pre-vault rows only)
Cash index closes ^GSPC / ^NDX, 13-week T-bill yield ^IRX (Yahoo), SPY / QQQ cash dividends and unadjusted closes
(dividend yield proxy). Futures: ESX / MNQX 1m real prices (close - adj) at the 16:00 ET close, the contract the
continuous series holds (its `contract` column), expiry = third Friday of the contract month.

## Basis (per NYSE day D, per market)
T = (expiry - D) / 365; use only days with T >= 20/365 (the timing mismatch between the 16:00 futures price and the
index close explodes for small T). q = trailing 365-day dividends / unadjusted ETF close. r = IRX / 100.
implied financing = ln(F / S) / T + q; basis spread b = implied financing - r (annualised).
Signal known at the end of D: z = (mean b over the last 20 usable days - mean b over the previous 252 usable days) /
sd of b over those 252 days (>= 126 needed).

## Tests (2, one per market; ES primary as the paper's own market)
T1 predictive: next-20-session log return of the futures (real prices, close D -> close D+20) on z; Newey-West (20
lags) t. Prediction: slope < 0.
T2 money: rule "long the Lucid day after D if z <= 0, flat if z > 0", vs always-long, 2011-2025 (as data allow),
Lucid funnel, block bootstrap (mean block 20 days), list fee, gross re-scaled to NQ 30,590 / ES 6,600 with costs unscaled.

## Decision (fixed now)
SUPPORTED only if: T1 slope < 0 with NW t <= -2.0 on ES AND slope < 0 on NQ, AND T2 beats always-long by >= $50 per
eval over the full period AND in each half (split 2018-01-01) on the market where it is traded (NQ, Lucid's main
product; ES reported beside it). Otherwise REJECTED; no other windows, thresholds or rates are tried under this
protocol. SUPPORTED -> forward paper test (it is a monthly-ish signal; history is ~15 years = few independent bets).
How we could be fooled: the T-bill is not the rate dealers finance at (T-bill vs SOFR/LIBOR spreads move 10-40 bps),
trailing dividends are not expected dividends, and the index close is not exactly synchronous with the futures price.
The 252-day de-meaning absorbs slow errors; fast ones add noise that biases toward finding nothing.

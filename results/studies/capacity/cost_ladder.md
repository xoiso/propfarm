# Trading cost by size — NQ/MNQ, RTH, Jun-Aug 2025 (capacity model v1)

Market order in and out, spread + market impact, per contract. Commission added in the USD column.
Backtests currently charge 0.25 pts round trip for spread (1-tick spread assumption).

| size | round-trip slippage, typical bucket (pts) | at 09:30 (pts) | MNQ own-book view (pts) | all-in USD per contract | extra vs backtest model (pts) |
|---|---|---|---|---|---|
| MNQ x1 | 0.53 | 0.68 | 0.88 | $2.77 | +0.28 |
| MNQ x5 | 0.53 | 0.68 | 1.31 | $2.77 | +0.28 |
| MNQ x10 | 0.53 | 0.68 | 1.63 | $2.77 | +0.28 |
| MNQ x40 | 1.29 | 1.59 | 2.73 | $4.28 | +1.04 |
| NQ x1 | 0.53 | 0.68 | — | $15.20 | +0.28 |
| NQ x5 | 1.46 | 1.79 | — | $33.70 | +1.21 |
| NQ x10 | 2.04 | 2.49 | — | $45.35 | +1.79 |
| NQ x25 | 3.41 | 3.75 | — | $72.80 | +3.16 |
| NQ x50 | 6.53 | 6.68 | — | $135.20 | +6.28 |

Liquidity per 30-minute bucket (medians; sigma = std of 1-minute price changes):

| bucket | half spread (pts) | best-level size (NQ) | NQ volume/min | MNQ volume/min | sigma 1m (pts) |
|---|---|---|---|---|---|
| 09:30 | 0.34 | 2 | 1625 | 4574 | 12.90 |
| 10:00 | 0.30 | 2 | 1150 | 3299 | 11.09 |
| 10:30 | 0.28 | 2 | 940 | 2572 | 8.77 |
| 11:00 | 0.27 | 2 | 798 | 2098 | 7.58 |
| 11:30 | 0.27 | 2 | 700 | 1753 | 7.02 |
| 12:00 | 0.27 | 2 | 618 | 1516 | 6.32 |
| 12:30 | 0.27 | 2 | 574 | 1338 | 6.36 |
| 13:00 | 0.27 | 2 | 537 | 1285 | 5.96 |
| 13:30 | 0.26 | 2 | 509 | 1186 | 5.68 |
| 14:00 | 0.27 | 2 | 546 | 1275 | 6.46 |
| 14:30 | 0.26 | 2 | 508 | 1104 | 6.19 |
| 15:00 | 0.26 | 2 | 540 | 1192 | 6.08 |
| 15:30 | 0.27 | 2 | 808 | 1666 | 6.74 |

Assumptions: see propfarm/farm/capacity.py (square-root impact Y=1, book levels of equal size, MNQ pooled = micros/10 against the NQ book). The MNQ own-book view uses MNQ's own minute volume. No MNQ quotes yet: MNQ's real spread is the main unknown.

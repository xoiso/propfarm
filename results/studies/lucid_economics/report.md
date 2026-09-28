# What an edge is worth inside LucidPro 50K (money model v1, 2026-09-27)

`propfarm/farm/economics.py`: buy one eval -> pass/fail under the real LucidPro rules -> funded account -> payouts
(balance above the $52,100 buffer, >= $500 per cycle, >= 3 days, best day <= 40% of the cycle, caps $2,000 then
$2,500, 90/10 split, 5 payouts, live stage valued at $0). Daily P&L normal (fat tails raise EV slightly); the
intraday low is a Brownian-bridge minimum. 20,000 attempts per cell; best of two payout policies (as soon as
possible vs wait for the cap). Grid: `ev_grid.csv`. Rules and sources: config/firms.yaml `lucid_pro_50k_funded`.

| after-cost Sharpe | best daily sd ($) | eval pass | EV per eval, $115 fee | EV per eval, $192 fee | days per attempt |
|---|---|---|---|---|---|
| -0.5 (typical: costs, no edge) | 600 | 21% | -$17 | -$94 | 16 |
| 0 | 600 | 26% | +$58 | -$19 | 18 |
| 0.25 | 250 | 29% | +$161 | +$84 | 93 |
| 0.5 | 250 | 35% | +$357 | +$281 | 108 |
| 0.75 | 250 | 41% | +$632 | +$555 | 123 |
| 1.0 | 250 | 47% | +$1,038 | +$962 | 142 |
| 1.5 | 150 | 66% | +$2,235 | +$2,158 | 409 |
| 2.0 | 150 | 80% | +$4,262 | +$4,186 | 482 |

What it means:
- Lucid is priced about fair against a trader with NO edge and profits from the typical trader whose costs make
  the edge negative. Any real after-cost edge turns the capped-loss structure into positive expected value.
- The economic bar is about Sharpe 0.5 after costs (~+$300 per eval), not the Sharpe 1.5-2 that our kill-criteria
  eval gate (>= 40% of evals passed within 60 days) effectively demands. ADOPTED 2026-09-27 as kill criteria v5
  (the owner delegated the call): every edge gate kept; the 40% gate replaced by "money-model EV >= +$150 per eval
  at the $192 list fee, bootstrapping the strategy's own test days". No past family changes verdict (all failed the
  edge gates).
- The money is slow: at Sharpe 1 one attempt takes ~7 months of trading days for ~$1,000. Parallel accounts scale
  it roughly linearly but with fully correlated risk.
- Unknowns: Lucid can change rules or fees; the 5-payout limit and 3-day minimum come from a third-party listing;
  the live stage (after 5 payouts) is valued at $0.

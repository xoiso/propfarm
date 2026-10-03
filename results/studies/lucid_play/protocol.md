# How to play the Lucid game (lucid_play@v1) — frozen 2026-09-29 before running

## Question (owner: "how do others pass / get paid with small accounts and fundeds — find the edge in that")
Evidence says almost no intraday trader has a market edge (Barber-Lee-Liu-Odean: < 1% of day traders reliably
profitable; Topstep 2025: 16.8% of combines passed, 33% of funded traders ever paid). So people who "win" either
have rare skill, got lucky, or play the RULES well. This study measures the last one: with NO market edge (random
direction), is there a rule-compliant way of playing the LucidPro 50K eval + funded account whose expected value per
eval bought beats the fee? And with the drift (long), does smarter play beat the naive 1-micro hold?

Rules (help center, re-checked 2026-09-29): eval $3,000 target, $2,000 EOD-trailing MLL (locks at $50,100 once the
balance reaches $52,100), $1,200 soft DLL, 4 minis / 40 micros, NO consistency rule in the eval ("pass in one trading
day" allowed). Funded: same MLL/lock, payout needs balance above $52,100, >= $500 cycle profit, >= 3 trading days,
largest day <= 40% of the cycle's profit; request >= $500, caps $2,000 then $2,500, 90% split, 5 payouts (then live,
valued $0). Banned and NOT used: hedging across accounts/firms, microscalping, HFT. Copiers across own accounts are
allowed but multiply risk, not edge (not modelled).

## Market paths (real, no model)
MNQX 1-minute bars 09:30 -> 16:44 ET of every session 2011-01 .. 2025-08 (pre-vault), rescaled to today's NQ
(30,590) so dollar risk is current. One bracket trade per day, entered at the 09:30 bar open: take-profit as a limit
(fills only when price trades 1 tick through), stop-loss as a stop (fills 1.5 ticks worse, at the bar open if it gaps
through), both touched in one minute -> the stop counts; otherwise exit at 16:44. Costs $0.85/side per micro plus half
a tick on entry. Direction: ZERO-EDGE mode = fair coin each day; DRIFT mode = always long.

## Policies (fixed grid, nothing tuned beyond it)
Eval: G = 1 micro, no bracket (the naive hold). B(tp, sl, n) = bracket with take-profit min(tp, what is left to the
$3,000 target), stop min(sl, room above the MLL - $50), n micros: tp in {remaining, $1,500}, sl in {$600, $1,150},
n in {10, 40} -> 8 bracket policies + G.
Funded: G = 1 micro, no bracket. S(tpd, sld) = daily bracket, take-profit tpd, stop min(sld, room - $50), 10 micros:
tpd in {$800, $1,500}, sld in {$500, $1,000} -> 4 + G; each x payout timing {as soon as allowed, wait for the cap}
-> 10 funded policies.
EV per eval = P(pass | eval policy) x expected trader payout (90%) | funded policy - fee (list $192; discounted $115
reported too). 20,000 attempts each, stationary block bootstrap of days (mean block 20), eval capped at 250 days,
funded at 500 days.

## Selection and validation (fixed now)
For each mode, pick the eval x funded pair with the highest EV using days 2011-01 .. 2018-12 only; report that pair
(and the naive G x G baseline) on days 2019-01 .. 2025-08.
- ZERO-EDGE mode: STRUCTURAL EDGE if the selected pair's validation EV at the LIST fee is >= +$100 AND beats G x G by
  >= $100 on validation. Otherwise: Lucid's structure is roughly fair to a no-edge trader, and "winners" are variance.
- DRIFT mode: BETTER PLAY if the selected pair beats G x G by >= $50 on validation.
Caveats written now: (1) fills are modelled on 1-minute bars; (2) Lucid's catch-all ("tactics that do not reflect
real-world trading conditions", "we fund real traders not opportunists") could be applied to aggressive one-day
passes - unverified; (3) rules and prices change; (4) live-account value after payout 5 is set to $0.

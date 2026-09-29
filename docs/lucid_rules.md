# Lucid Trading rules - reference for backtests

**Status:** verified against Lucid's official help center on **2026-09-26**; re-verified **2026-09-29** (eval article
updated 2026-08-26, payouts article 2026-08-06): 50K target $3,000, $2,000 EOD trailing MLL, $1,200 DLL, 4 minis /
40 micros, one-time fee, payout rules as below - no differences from this file or config/firms.yaml. Prop firms change rules without
notice. **Re-verify on lucidtrading.com / support.lucidtrading.com before buying or trading any live eval**, and
update `config/firms.yaml` (which is what the code actually enforces) if anything differs.

## How the code uses these rules
- Every simulated eval enforces these rules as hard constraints. How they gate a verdict changed over time
  (`config/kill_criteria.yaml`): v2/v3 - any max-loss breach anywhere in the stitched test = FAIL; v4 - a breach
  fails that eval only, PASS needed >= 40% of 60-day evals passed; v5 (current) - expected $ per eval bought
  (eval -> funded -> payouts, `propfarm/farm/economics.py`) must be >= +$150 at the list fee.
- The daily loss limit is a soft breach: that day is flattened at the limit and no more trades are taken that
  session. The account is not failed by it, but the max-loss check sees the loss.
- Position size must stay within the contract limit.
- Both the **official** rules and the **owner-stated** rules below are enforced until Iso confirms which is right.

## LucidPro evaluation (one step, one-time fee, no activation fee)

| Account | Profit target | Max loss (EOD trailing) | Initial trail balance (lock trigger) | Locks at | Daily loss limit | Max contracts |
|---|---|---|---|---|---|---|
| $25K | $1,250 | $1,000 | $26,100 | $25,100 | none | 2 mini / 20 micro |
| $50K | $3,000 | $2,000 | $52,100 | $50,100 | $1,200 | 4 mini / 40 micro |
| $100K | $6,000 | $3,000 | $103,100 | $100,100 | $1,800 | 6 mini / 60 micro |
| $150K | $9,000 | $4,500 | $154,600 | $150,100 | $2,700 | 10 mini / 100 micro |

- **Max loss limit:** trails the highest **end-of-day closing** balance (never intraday highs), checked against live
  equity during the day. Stops trailing once the balance exceeds the initial trail balance (size + MLL + $100) and
  locks at size + $100.
- **Consistency:** none in the evaluation. (LucidPro applies a consistency rule only in the FUNDED stage, for
  payouts: 40% for accounts bought on/after 2025-11-28 15:00 ET, 35% before.)
- **Daily loss limit:** hitting it locks trading until the next session; the account is not failed.

## Where Iso's stated rules differ from the official page (flagged 2026-09-26)
| Rule | Iso stated | Official LucidPro page |
|---|---|---|
| When the MLL stops trailing | once balance exceeds initial balance **+ profit target** (e.g. $53,000 on 50K) | once balance exceeds initial balance **+ MLL + $100** (e.g. $52,100), locking at $50,100 |
| Consistency during the evaluation | 50%: no day > half of total profit | **none** in the evaluation (50% is the **LucidFlex** eval rule; LucidPro's 40% applies to funded payouts) |

Everything else matched: targets, max loss amounts, end-of-day trailing from the highest close, DLL as a lockout,
one-step with one-time fee.

## Sources
- LucidPro Evaluation Account - https://support.lucidtrading.com/en/articles/12890029-lucidpro-evaluation-account
- LucidPro Drawdown - https://support.lucidtrading.com/en/articles/12890136-lucidpro-drawdown
- LucidPro Consistency Percentage - https://support.lucidtrading.com/en/articles/12890109-lucidpro-consistency-percentage
- LucidPro Daily Loss Limit - https://support.lucidtrading.com/en/articles/12890122-lucidpro-daily-loss-limit

## Session rule found 2026-09-26 (Lucid help center, "Allowed Trading Times")
- LucidPro / LucidFlex / LucidDirect: all positions must be closed by **4:45 PM ET, Mon-Fri**; Lucid auto-liquidates
  anything still open (this is not a failure). Trading resumes 6:00 PM ET Sun-Thu. On holidays with early closes,
  positions must be closed before that close. No overnight or weekend holds.
- NOT enforced in the 2026-09-26 v2 runs (sweep_reclaim held 100 test trades past the cutoff, orb 11 - mostly
  holiday early closes, iv_walls 5, open_fade 1). Logged in results/ledger/corrections.jsonl.
- ENFORCED from kill criteria v3 (2026-09-26): exit at the open of the 16:44 ET bar, and at the open of the last bar
  before any early close; no new entries until the 18:00 ET reopen. Pinned by tests/test_prop_rules.py.
- Source: https://support.lucidtrading.com/en/articles/11404729-allowed-trading-times

## LucidPro funded stage and fees (verified 2026-09-27) - used by the money model only
- Funded MLL: same as the evaluation ($2,000 on 50K, trails end-of-day, locks at $50,100 once $52,100 is reached).
  DLL $1,200 (optional; fixed or 60% of peak EOD). 4 minis / 40 micros, no scaling plan.
- Payouts: 90/10 split; cycle needs >= $500 profit and the largest day <= 40% of the cycle's profit (resets after
  each payout); balance must stay above the $52,100 buffer; request >= $500; max $2,000 (1st), $2,500 after.
- Third-party listing (funded.now), not on the help center: $192 list fee (~$115 discounted), free activation,
  $115 reset, >= 3 trading days per cycle, 5 payouts before the account converts to live.
- Live: one live account per funded account with >= 1 payout; $0 start, EOD drawdown, daily payouts, no DLL.
- Sources: support.lucidtrading.com articles 12890092 (payouts), 12890069 (funded), 12890109 (consistency),
  12890136 (drawdown), 13425130 (live); funded.now/propfirm/lucid-trading/lucidpro-50000.
- The money model (propfarm/farm/economics.py) and kill criteria v5 read config/firms.yaml lucid_pro_50k_funded.

## Approved products and commissions (help center, checked 2026-09-27)
- Index: ES, MES, NQ, MNQ, RTY, M2K, NKD, YM, MYM. Currencies: 6A 6B 6C 6E 6J 6S 6N. Energy: CL, MCL, QM, QG, NG.
  Metals: PL, HG, GC, MGC, SI, SIL. Ags: HE, LE, ZS, ZC, ZL, ZM, ZW. Treasuries (ZN/ZB/ZF) are NOT on the list.
- Commission per side: MNQ/MES/M2K $0.50, NQ/ES/RTY $1.75 (our cost model keeps $0.85/side for micros - conservative).
- Source: https://support.lucidtrading.com/en/articles/11508978-approved-products-and-commissions

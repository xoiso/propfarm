"""Money model of the LucidPro funnel (propfarm/farm/economics.py)."""
import numpy as np
import pandas as pd

from propfarm.farm import economics as E


def test_steady_winner_passes_and_is_paid_by_the_rules():
    # +$200 every day, no noise: eval passes on day 15 ($3,000); funded payouts follow the cycle rules exactly
    r = E.funnel(200.0, 1e-9, n=50, seed=0, payout_at="asap")
    assert r["p_pass"] == 1.0 and r["median_eval_days"] == 15
    assert r["payouts_if_funded"] == 5                     # stops at the 5-payout limit
    r2 = E.funnel(200.0, 1e-9, n=50, seed=0, payout_at="cap")
    assert r2["payout_to_trader_if_funded"] == 0.9 * (2000 + 4 * 2500)
    assert r2["payout_to_trader_if_funded"] > r["payout_to_trader_if_funded"]


def test_steady_loser_never_passes():
    r = E.funnel(-100.0, 1e-9, n=50, seed=0)
    assert r["p_pass"] == 0.0 and r["ev_per_eval"] == -r["fee"]


def test_ev_rises_with_edge():
    ev = [E.funnel(s * 300 / np.sqrt(252), 300, n=4000, seed=1)["ev_per_eval"] for s in (-0.5, 0.0, 1.0, 2.0)]
    assert all(b > a for a, b in zip(ev, ev[1:]))


def test_bootstrap_sampler_uses_recorded_days():
    days = pd.DataFrame({"pnl": [100.0, 100.0], "low": [0.0, 0.0]})
    r = E.funnel(n=20, seed=0, sampler=E.bootstrap_days(days, size=2))
    assert r["p_pass"] == 1.0 and r["median_eval_days"] == 15

"""screen500 generator: fixed rule set, every entry idea produces orders, no lookahead (small audit)."""
import collections

from propfarm.lab.audit import audit, cutoffs
from propfarm.lab.registry import Context, Family
from propfarm.strategies import screen
from tests.synth import make


def test_rule_set_is_fixed_and_covers_every_idea():
    a, b = screen.generate(), screen.generate()
    assert a == b and len(a) == 500 and len({r["id"] for r in a}) == 500
    assert len(screen.grammar()) == 28512
    kinds = collections.Counter(r["kind"] for r in a)
    assert set(kinds) == {"orb", "mom", "gap", "vwap", "pdhl", "tod"}


def test_one_rule_per_idea_has_orders_and_no_lookahead():
    rules = screen.generate()
    pick = {}
    for r in rules:
        pick.setdefault((r["kind"], r.get("mode", r.get("dir"))), r)
    by_id = {r["id"]: r for r in pick.values()}
    fam = Family("screen_test", 1, "t", {"rule_id": sorted(by_id)},
                 lambda c, p: screen.signals(c.days, c.d1, {**by_id[p["rule_id"]], "filter": "none"}))
    m1, d1 = make(days=160, seed=4)
    ctx = Context(m1, d1)
    for rid in by_id:
        assert len(fam.signals(ctx, {"rule_id": rid})) > 0, by_id[rid]
    assert audit([(fam, {"rule_id": i}) for i in sorted(by_id)], ctx, cutoffs(ctx, n_random=4)) == []

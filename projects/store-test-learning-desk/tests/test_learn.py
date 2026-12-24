"""Expected values here were worked out by hand from the formulas, not copied from the program."""
import math

import pytest

from testlearning import learn
from testlearning.ledger import LedgerError, parse

HEAD = "test_id,ended,store,vertical,play,source,shared,planned_visitors,visitors_a,orders_a,visitors_b,orders_b\n"


def row(tid="T1", ended="2026-01-05", store="Home 1", vertical="Home", play="Timer", source="log", shared="yes",
        planned=2000, va=1000, oa=50, vb=1000, ob=60):
    return f"{tid},{ended},{store},{vertical},{play},{source},{shared},{planned},{va},{oa},{vb},{ob}\n"


def ledger(*rows):
    return parse(HEAD + "".join(rows))


def test_uplift_and_its_noise_by_hand():
    t = ledger(row())[0]
    # 60/50 = 1.2; variance = 0.95/50 + 0.94/60 = 0.019 + 0.015667
    assert t.y == pytest.approx(math.log(1.2))
    assert t.v == pytest.approx(0.0346667, abs=1e-6)


def test_split_check_by_hand():
    # 5000 v 5300: chi2 = 2 * 150^2 / 5150 = 8.738, p = 0.0031 -> odd but allowed
    # 5000 v 5500: chi2 = 2 * 250^2 / 5250 = 23.81, p = 0.000001 -> broken
    assert learn.split_p(5000, 5300) == pytest.approx(0.00312, abs=2e-5)
    assert learn.split_p(5000, 5500) < 2e-6
    ok, bad = ledger(row(va=5000, oa=200, vb=5300, ob=210), row("T2", va=5000, oa=200, vb=5500, ob=210))
    assert learn.judge(ok, "Home 1", learn.Rules()).used
    j = learn.judge(bad, "Home 1", learn.Rules())
    assert not j.used and j.reason == "split"


def test_each_kind_of_bad_evidence_is_left_out_for_its_own_reason():
    case, tiny, private = ledger(
        row("C", source="case_study"), row("S", oa=12, ob=29), row("P", store="Home 2", shared="no"))
    r = learn.Rules()
    assert learn.judge(case, "Home 1", r).reason == "case_study"
    assert learn.judge(tiny, "Home 1", r).reason == "few_orders"
    assert learn.judge(private, "Home 1", r).reason == "private"
    assert learn.judge(private, "Home 2", r).used, "a store may always learn from its own tests"


def test_stopping_early_warns_but_does_not_remove():
    t = ledger(row(planned=9000))[0]
    j = learn.judge(t, "Home 1", learn.Rules())
    assert j.used and j.warning == "stopped_early"


def test_shrinkage_weights_by_hand():
    # play .04, vertical .02, store .02, test noise variance .0006
    # total .0016 + .0004 + .0004 + .0006 = .0030
    # same store .0024/.0030 = .8; same vertical .0020/.0030; other vertical .0016/.0030
    comp = learn.Components(play=.04, vertical=.02, store=.02)
    tests = [learn.Point("Home 1", "Home", .06, .0006)]
    for store, vertical, want in (("Home 1", "Home", .048), ("Home 2", "Home", .04), ("Beauty 1", "Beauty", .032)):
        m, var, w = learn.condition(tests, store, vertical, comp)
        assert m == pytest.approx(want)
        assert w[0] * .06 == pytest.approx(want)
    assert var == pytest.approx(.0024 - .0016 ** 2 / .0030)


def test_no_evidence_means_expect_nothing_with_wide_doubt():
    m, var, w = learn.condition([], "Home 1", "Home", learn.Components(.04, .02, .02))
    assert m == 0 and var == pytest.approx(.0024) and len(w) == 0


def test_contributions_add_up_to_the_estimate():
    ts = ledger(row("A", va=30000, oa=900, vb=30000, ob=990),
                row("B", store="Home 2", va=20000, oa=700, vb=20000, ob=690),
                row("C", store="Beauty 1", vertical="Beauty", va=20000, oa=700, vb=20000, ob=760))
    e = learn.Learner(ts, learn.Rules()).estimate("Timer", "Home 1", "Home")
    assert sum(c.points for c in e.contributions) == pytest.approx(e.uplift * 100)
    assert e.low < e.uplift < e.high
    assert e.uplift < .10, "the raw +10% must be pulled towards zero"


def test_win_library_reads_winners_only():
    ts = ledger(row("W", va=30000, oa=900, vb=30000, ob=1080),
                row("L", store="Home 2", va=30000, oa=900, vb=30000, ob=720))
    assert learn.win_library(ts, "Timer").uplift == pytest.approx(.20)
    assert learn.win_library(ts, "Timer").wins == 1
    assert learn.win_library(ts, "Other").uplift == 0


def test_value_of_a_test_by_hand():
    # A certain +2% on 10,000 visitors a day at 2% and $100 with 50% margin:
    # daily margin 10000*.02*100*.5 = 10,000. 28 days at half traffic .02*14 + 152 days *.02 = 3.32 days of margin
    v = learn.trial_value(mean=.02, var=1e-12,
                          daily_visitors=10000, conversion=.02, aov=100, margin=.5, build_cost=4000)
    assert v.gain == pytest.approx(33200, rel=1e-4)
    assert v.net == pytest.approx(29200, rel=1e-4)


def test_doubt_is_worth_money_only_when_the_store_can_read_the_answer():
    big = learn.trial_value(0.0, .0016, 20000, .03, 80, .4, 0).gain
    small = learn.trial_value(0.0, .0016, 50, .03, 80, .4, 0).gain
    assert big / 20000 > 3 * small / 50


def test_a_private_test_never_moves_another_store_not_even_through_the_spread():
    base = [row("A", va=30000, oa=900, vb=30000, ob=930), row("B", store="Home 2", va=30000, oa=900, vb=30000, ob=950)]
    secret = row("X", store="Home 3", shared="no", va=30000, oa=900, vb=30000, ob=1500)
    a = learn.Learner(ledger(*base), learn.Rules()).estimate("Timer", "Home 1", "Home")
    b = learn.Learner(ledger(*base, secret), learn.Rules()).estimate("Timer", "Home 1", "Home")
    assert (a.uplift, a.low, a.high) == (b.uplift, b.low, b.high)
    own = learn.Learner(ledger(*base, secret), learn.Rules()).estimate("Timer", "Home 3", "Home")
    assert own.uplift > a.uplift


@pytest.mark.parametrize("bad, says", [
    ("nonsense", "Missing column"),
    (HEAD, "no tests"),
    (HEAD + row() + row(), "line 3: test_id T1 is already used on line 2"),
    (HEAD + row(oa=2000), "line 2: orders_a is larger than visitors_a"),
    (HEAD + row(ob="x"), "line 2: orders_b must be a whole number"),
    (HEAD + row(ended="05/01/2026"), "line 2: ended must be a date like 2026-03-31"),
    (HEAD + row() + row("T2", vertical="Beauty"), "line 3: Home 1 is Home on line 2 and Beauty here"),
    (HEAD + row(source="rumour"), "line 2: source must be log or case_study"),
])
def test_a_bad_ledger_names_the_line(bad, says):
    with pytest.raises(LedgerError) as e:
        parse(bad)
    assert any(says in p for p in e.value.problems), e.value.problems


def test_one_no_makes_the_whole_store_private():
    ts = ledger(row("A"), row("B", shared="no"))
    assert not any(t.shared for t in ts)

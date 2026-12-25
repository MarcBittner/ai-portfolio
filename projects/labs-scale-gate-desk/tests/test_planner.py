import itertools
import random

import pytest
from helpers import bet, evidence, folio, service

from gatedesk.models import People
from gatedesk.planner import MONTHS, NoPlan, even_share, hire, options, plan

# A 1,200k bet is worth 100k in each month it is live. Months are counted from 0; the year has 12.


def one(p, id="a"):
    return next(r for r in p.rows if r.id == id)


def test_a_bet_that_starts_now_earns_from_the_month_after_its_build():
    p = plan(folio([bet()]))
    assert (one(p).start, one(p).live, one(p).hub) == (0, 3, "West")
    assert p.value_k == pytest.approx(900)


def test_two_bets_for_the_same_people_run_one_after_the_other_and_waiting_costs_a_month():
    a, b = bet("a", build=People(eng=3)), bet("b", build=People(eng=3), benefit_k=600)
    p = plan(folio([a, b]))
    # b waits for a's people (month 3) and needs one month more to get back into the work: live in 7.
    assert (one(p, "a").start, one(p, "b").start, one(p, "b").live) == (0, 3, 7)
    assert p.value_k == pytest.approx(9 * 100 + 5 * 50)


def test_people_who_run_a_live_product_are_gone_for_the_next_build():
    a = bet("a", build=People(eng=3), run=People(eng=2))
    b = bet("b", build=People(eng=3), run=People(eng=2), benefit_k=600)
    p = plan(folio([a, b]))
    assert one(p, "a").state == "now"
    assert one(p, "b").state == "parked"
    assert "agent and app engineers in West" in one(p, "b").why
    assert "A (3)" in one(p, "b").why


def test_data_that_must_stay_keeps_the_work_in_its_hub():
    b = bet(data="West", build=People(qual=2))
    p = plan(folio([b], west=(4, 2, 1), east=(4, 2, 5)))
    assert one(p).state == "parked"
    free = plan(folio([bet(build=People(qual=2))], west=(4, 2, 1), east=(4, 2, 5)))
    assert (one(free).hub, one(free).live) == ("East", 4)


def test_a_service_three_bets_need_is_built_once():
    bets = [bet(i, needs=["audit"], build=People(eng=1)) for i in "abc"]
    p = plan(folio(bets, [service()], west=(4, 2, 2)))
    # Two platform people build it in months 0 and 1; each bet uses it in its last build month, 2.
    assert [(s.id, s.start, s.live) for s in p.services] == [("audit", 0, 2)]
    assert [r.live for r in p.rows] == [3, 3, 3]
    assert all(not r.own_copies for r in p.rows)


def test_a_service_only_one_bet_needs_is_built_as_its_own_copy_when_that_is_faster():
    s = service(months=5)
    p = plan(folio([bet(needs=["audit"])], [s]))
    assert (p.services, one(p).own_copies, one(p).live) == ([], ["audit"], 4)


def test_continue_holds_the_build_people_and_counts_at_the_odds():
    p = plan(folio([bet(evidence=evidence(cases=5))]))
    r = one(p)
    # Two trial months, then three build months: live in month 5, 7 months x 100k x 0.35.
    assert (r.verdict, r.start, r.build_from, r.live) == ("continue", 0, 2, 5)
    assert p.value_k == pytest.approx(245)


def test_an_extension_runs_even_when_no_build_people_can_be_held():
    a = bet("a", build=People(eng=3), run=People(eng=3))
    b = bet("b", build=People(eng=3), trial=People(eng=1), evidence=evidence(cases=5))
    p = plan(folio([a, b]))
    r = one(p, "b")
    assert (r.state, r.start, r.build_from, r.live, r.value_k) == ("trial", 0, None, None, 0)
    assert "agent and app engineers in West" in r.why


def test_a_promise_moves_the_others_and_shows_its_price():
    a, b = bet("a", build=People(eng=3)), bet("b", build=People(eng=3), benefit_k=600, call="now")
    p = plan(folio([a, b]))
    assert (one(p, "b").start, one(p, "a").start) == (0, 3)
    assert p.value_k == pytest.approx(9 * 50 + 5 * 100)


def test_a_promise_that_cannot_be_kept_names_the_missing_people():
    b = bet(build=People(qual=3), call="now")
    with pytest.raises(NoPlan, match="3 validation engineers.*West.*2"):
        plan(folio([b]))


def test_two_promises_that_exclude_each_other_are_refused():
    a, b = (bet(i, build=People(eng=3), call="now") for i in "ab")
    with pytest.raises(NoPlan, match="A.*B|together"):
        plan(folio([a, b]))


def test_a_called_stop_is_kept():
    assert one(plan(folio([bet(call="stop")]))).state == "stopped"


def test_sharing_people_evenly_finishes_everything_late():
    a, b = bet("a", build=People(eng=4)), bet("b", build=People(eng=4))
    e = even_share(folio([a, b]))
    # Half the people each: three months of work take six. Then 6 months x 100k x 2.
    assert [r.live for r in e.rows] == [6, 6]
    assert e.value_k == pytest.approx(1200)
    # One after the other: live in 3 and in 7.
    assert plan(folio([a, b])).value_k == pytest.approx(900 + 500)


def test_the_next_hire_is_worth_something_only_where_people_are_short():
    a, b = bet("a", build=People(qual=2)), bet("b", build=People(qual=2), benefit_k=600)
    f = folio([a, b], west=(4, 2, 3), hire_month=0)
    today = plan(f).value_k
    # With a fourth validation engineer b starts now: live in 3 instead of 7.
    assert hire(f, today, "West", "qual").gain_k == pytest.approx(200)
    assert hire(f, today, "West", "eng").gain_k == 0


def brute(f):
    best = 0.0
    opts = [[None, *options(b, f)] for b in f.bets]
    for pick in itertools.product(*opts):
        load = {}
        for o in filter(None, pick):
            for cell, n in o.load.items():
                load[cell] = load.get(cell, 0) + n
        if all(n <= f.free(h, s, m) + 1e-9 for (h, s, m), n in load.items()):
            best = max(best, sum(o.value_k for o in pick if o))
    return best


@pytest.mark.parametrize("seed", range(12))
def test_no_combination_beats_the_plan(seed):
    r = random.Random(seed)
    hubs = [r.choice(["West", "East"]) for _ in "abc"]
    bets = [
        bet(
            i, benefit_k=r.randrange(300, 4000, 100), hub=hub, data=r.choice(["any", hub]),
            build=People(eng=r.randint(1, 3), qual=r.randint(0, 2)), months=r.randint(2, 5), run=People(eng=r.choice([0, 1])),
            evidence=evidence(cases=r.choice([5, 60])),
        )
        for i, hub in zip("abc", hubs, strict=True)
    ]
    f = folio(bets, west=(3, 1, 2), east=(3, 1, 1))
    assert plan(f).value_k == pytest.approx(brute(f), abs=0.5)


def test_no_pool_is_ever_overbooked_in_the_sample():
    from gatedesk.sample import sample

    f = sample()
    p = plan(f)
    assert len(p.pools) == 6
    for pool in p.pools:
        assert len(pool.used) == MONTHS
        assert all(u <= pool.free + 1e-6 for u in pool.used)

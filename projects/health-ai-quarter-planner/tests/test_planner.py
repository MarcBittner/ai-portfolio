import itertools
import random

import pytest
from helpers import agreement, portfolio, work

from aiquarter.models import ROLES, Away, Reply, Table
from aiquarter.planner import Planner, compare, hires, plan, ways


def by_id(result):
    return {d["id"]: d for d in result["decisions"]}


def three(**kw):
    # One engineer, 13 weeks. X+Z = 13 weeks, $170k. Y+Z = 11 weeks, $160k. X+Y = 14 weeks: too long.
    return portfolio([work("x", 100, data_engineer=8), work("y", 90, data_engineer=6),
                      work("z", 70, data_engineer=5)], **kw)


def test_best_mix_is_not_the_top_of_the_list():
    r = plan(three())
    assert r["total_k"] == 170 and r["chosen"] == ["x", "z"]
    assert by_id(r)["y"]["status"] == "hold"
    # Worked top down: X is live in week 8, Y in week 14, Z in week 19. Only X makes the quarter.
    assert (r["list_order"]["total_k"], r["list_order"]["on_time"]) == (100, 1)


def test_hold_says_what_it_would_push_out_and_what_that_costs():
    y = by_id(plan(three()))["y"]
    assert y["swap"] == {"cost_k": 10, "out": ["Work x"], "in": ["Work y"]}


def test_pinning_forces_the_swap():
    p = three()
    p.works[1].pinned = True
    r = plan(p)
    assert r["total_k"] == 160 and r["chosen"] == ["y", "z"]


def test_pins_that_do_not_fit_together_are_reported():
    p = three()
    p.works[0].pinned = p.works[1].pinned = True
    r = plan(p)
    assert r["total_k"] == 170 and "do not fit together" in r["warnings"][0]


def test_one_more_person_only_helps_in_the_tight_role():
    more = {h["role"]: h for h in hires(three(), plan(three()))}
    assert more["data_engineer"]["gain_k"] == 90 and more["data_engineer"]["adds"] == ["Work y"]
    assert more["ai_engineer"]["gain_k"] == 0


def test_shared_table_is_paid_for_once():
    # P + Q share a 4 week table: 4+3+3 = 10 weeks, $120k. R alone: 9 weeks, $100k. R + P: 16 weeks.
    tables = [Table(id="t", name="T", agreements=["open"]),
              Table(id="s", name="Shared", agreements=["open"], build_weeks=4)]
    p = portfolio([work("p", 60, ("s",), data_engineer=3), work("q", 60, ("s",), data_engineer=3),
                   work("r", 100, data_engineer=9)], tables=tables)
    r = plan(p)
    assert r["chosen"] == ["p", "q"]
    assert sorted(d["live_week"] for d in r["decisions"] if d["live_week"]) == [7, 10]


def test_approval_wait_decides_whether_a_date_can_be_met():
    # 45 days = 7 weeks, then 4 weeks of work: live in week 11, due in week 10.
    w = work("w", 50, host="vendor_us", ai_engineer=4, due_week=10)
    r = by_id(plan(portfolio([w], agreements=[agreement(outside="ask", notice_days=45)])))["w"]
    assert (r["status"], r["earliest_week"]) == ("late", 11)
    # 30 days = 5 weeks: starts in week 6, live in week 9.
    r = by_id(plan(portfolio([w], agreements=[agreement(outside="ask", notice_days=30)])))["w"]
    assert (r["status"], r["start_week"], r["live_week"]) == ("later", 6, 9)


def test_a_renewal_holds_the_launch_but_not_the_build():
    a = agreement(ends="2027-03-01", notice_days=60)
    r = by_id(plan(portfolio([work("w", 50, ai_engineer=4)], agreements=[a])))["w"]
    assert (r["status"], r["start_week"], r["live_week"]) == ("start", 1, 9)


def linked(**kw):
    """A shared table that joins two person-level sources, one of which must first approve the link (30 days)."""
    return portfolio([work("w", 50, ("joined",), ai_engineer=1)], agreements=[agreement("a", link="ask"), agreement("b")],
                     tables=[Table(id="joined", name="Joined", agreements=["a", "b"], build_weeks=2)], **kw)


def test_people_are_not_linked_in_a_table_before_the_owner_approves_the_link():
    # The answer comes by the end of week 5. Table in weeks 6 and 7, build in week 8.
    d = by_id(plan(linked()))["w"]
    assert [(b["kind"], b["from"], b["to"]) for b in d["bars"]] == [("wait", 1, 5), ("table", 6, 7), ("build", 8, 8)]
    yes = Reply(work="w", agreement="a", rule="link", answer="granted")
    assert by_id(plan(linked(replies=[yes])))["w"]["live_week"] == 3


def test_a_table_waits_for_a_purpose_approval_but_not_for_a_vendor_approval():
    tables = [Table(id="t", name="T", agreements=["open"], build_weeks=2)]
    w = work("w", 50, host="vendor_us", ai_engineer=1)
    for terms, first in (({"outside": "ask"}, 1), ({"purposes": None}, 6)):
        d = by_id(plan(portfolio([w], agreements=[agreement(**terms)], tables=tables)))["w"]
        assert next(b["from"] for b in d["bars"] if b["kind"] == "table") == first


def test_nobody_works_on_the_data_between_the_end_of_an_agreement_and_its_renewal():
    # It ends on the Friday of week 2. The renewal comes by the end of week 4. Four weeks of work: 1, 2, 5 and 6.
    r = plan(portfolio([work("w", 50, ai_engineer=4)], agreements=[agreement(ends="2027-01-15", notice_days=28)]))
    ai = next(x for x in r["load"] if x["role"] == "ai_engineer")
    assert [w["used"] for w in ai["weeks"]][:7] == [1, 1, 0, 0, 1, 1, 0]
    assert by_id(r)["w"]["live_week"] == 6


def test_wasted_weeks_are_counted_only_inside_the_quarter():
    p = portfolio([work("w", 50, method="train", ai_engineer=20)], agreements=[agreement(train="no")])
    assert plan(p)["list_order"]["wasted_weeks"] == 13


def test_a_swap_names_the_work_that_comes_in_as_well():
    # A alone fills 12 weeks. B (6) and C (6) fit together, and are worth 10 less than A.
    p = portfolio([work("a", 100, data_engineer=12), work("b", 50, data_engineer=6), work("c", 40, data_engineer=6)])
    assert by_id(plan(p))["b"]["reason"] == ("No room for it. Put it in and Work a must go, which makes room for Work c: "
                                             "the plan is worth $10k less.")


def test_one_more_person_names_the_work_that_drops_out():
    # One engineer: A + B = 13 weeks. With two, C needs both of them for all of its time and A + C beats A + B.
    p = portfolio([work("a", 60, data_engineer=3), work("b", 10, data_engineer=10), work("c", 100, data_engineer=21)])
    h = next(x for x in hires(p, plan(p)) if x["role"] == "data_engineer")
    assert (h["gain_k"], h["adds"], h["drops"]) == (90, ["Work c"], ["Work b"])


def test_a_forced_change_says_the_reader_forced_it():
    before = three()
    after = before.model_copy(deep=True)
    after.works[1].pinned = True
    y = next(c for c in compare(plan(before), plan(after)) if c["id"] == "y")
    assert y["why"].startswith("You forced it in.")


def test_the_earlier_date_goes_first():
    p = portfolio([work("a", 500, data_engineer=5), work("b", 10, data_engineer=5, due_week=5)])
    d = by_id(plan(p))
    assert (d["b"]["live_week"], d["a"]["live_week"]) == (5, 10)


def test_a_build_is_not_begun_weeks_before_its_other_half_can_be():
    # The engineer is booked for weeks 1 to 5, so the AI part of b waits for week 6 too.
    p = portfolio([work("a", 50, data_engineer=5, due_week=5), work("b", 50, data_engineer=1, ai_engineer=1)])
    r = plan(p)
    assert (by_id(r)["b"]["start_week"], by_id(r)["b"]["live_week"]) == (6, 6)
    ai = next(x for x in r["load"] if x["role"] == "ai_engineer")
    assert [w["used"] for w in ai["weeks"]][:7] == [0, 0, 0, 0, 0, 1, 0]


def test_no_more_than_two_people_help_on_one_piece():
    r = by_id(plan(portfolio([work("w", 1, data_engineer=6)], team={"data_engineer": 4})))["w"]
    assert r["live_week"] == 3


def test_checks_start_when_the_build_is_done():
    r = by_id(plan(portfolio([work("w", 1, ai_engineer=2, analyst=2, privacy=1)])))["w"]
    assert r["live_week"] == 4
    assert [(b["kind"], b["from"], b["to"]) for b in r["bars"]] == [("build", 1, 2), ("check", 3, 4)]


def test_run_work_and_absence_come_off_the_top():
    p = portfolio([work("w", 1, data_engineer=3)], away=[Away(role="data_engineer", from_week=2, to_week=4, people=1)])
    assert by_id(plan(p))["w"]["live_week"] == 6
    p.team["data_engineer"].run = 0.5
    # Half a person: week 1, then weeks 5 to 9 give the other 2.5.
    assert by_id(plan(p))["w"]["live_week"] == 9


def test_a_forbidden_use_never_takes_people_from_the_plan():
    p = three(agreements=[agreement("open"), agreement("shut", train="no")],
              tables=[Table(id="t", name="T", agreements=["open"]), Table(id="s", name="S", agreements=["shut"])])
    p.works.append(work("bad", 9000, ("s",), method="train", data_engineer=4, running=True, pinned=True))
    r = plan(p)
    assert r["total_k"] == 170 and by_id(r)["bad"]["status"] == "stop"
    assert "agreement" in r["warnings"][0]
    # Worked from the top, the forbidden work burns 4 weeks before the review finds it.
    assert r["list_order"]["wasted_weeks"] == 4


def test_ways_out_are_minimal_and_replanned():
    a = [agreement("open"), agreement("shut", train="no", outside="no")]
    t = [Table(id="t", name="T", agreements=["open"]), Table(id="s", name="S", agreements=["shut"])]
    w = work("w", 100, ("s",), method="train", host="vendor_us", ai_engineer=2)
    p = portfolio([w], agreements=a, tables=t)
    options = ways(p, "w")
    assert [o["changes"] for o in options] == [["rules", "own"]]
    assert options[0]["work"]["value_k"] == 65 and options[0]["work"]["effort"]["ai_engineer"] == 4
    assert options[0]["total_k"] == 65 and options[0]["status"] == "start"


def test_dropping_an_optional_table_clears_its_agreement():
    a = [agreement("open"), agreement("shut", purposes=["research"])]
    t = [Table(id="t", name="T", agreements=["open"]), Table(id="s", name="S", agreements=["shut"])]
    w = work("w", 100, uses=[{"table": "t"}, {"table": "s", "share_lost": 25}], ai_engineer=2)
    options = ways(portfolio([w], agreements=a, tables=t), "w")
    assert [(o["changes"], o["work"]["value_k"]) for o in options] == [(["drop:s"], 75)]
    # The same table as a required source leaves no way out.
    w = work("w", 100, ("t", "s"), ai_engineer=2)
    assert ways(portfolio([w], agreements=a, tables=t), "w") == []


def test_compare_names_the_cause():
    before = three()
    after = before.model_copy(deep=True)
    after.works[0].purpose = "research"
    changes = {c["id"]: c for c in compare(plan(before), plan(after))}
    assert (changes["x"]["before"], changes["x"]["after"]) == ("later", "stop")
    assert "research" in changes["x"]["why"]
    assert changes["y"]["after"] in ("start", "later") and "Work x" in changes["y"]["why"]


def brute(p):
    """Every combination, with every order of the stages inside each role, and no pruning."""
    pl, best = Planner(p), 0
    for mask in range(1 << len(p.works)):
        stages = pl.stages(mask)
        if stages is None or pl.worth(mask) <= best:
            continue
        per_role = [[k for k, s in stages.items() if s.role == r] for r in ROLES]
        for turns in itertools.product(*(itertools.permutations(x) for x in per_role)):
            if fits(pl, stages, [list(t) for t in turns]):
                best = pl.worth(mask)
                break
    return best


def fits(pl, stages, queues):
    state = pl.empty()
    while any(queues):
        ready = [q for q in queues if q and all(b in state.done for b in stages[q[0]].after)]
        if not ready:
            return False
        k = ready[0].pop(0)
        state = pl.put(state, k, stages[k])
        if state is None:
            return False
    return True


@pytest.mark.parametrize("seed", range(40))
def test_search_matches_brute_force(seed):
    rnd = random.Random(seed)
    tables = [Table(id="t", name="T", agreements=["open"]),
              Table(id="s", name="S", agreements=["open"], build_weeks=rnd.randint(1, 4)),
              Table(id="u", name="U", tables=["s"], build_weeks=1)]
    works = [work(f"w{i}", rnd.randint(10, 99), (rnd.choice("tsu"),), data_engineer=rnd.randint(1, 6),
                  ai_engineer=rnd.randint(1, 6), analyst=rnd.randint(1, 4), due_week=rnd.randint(7, 13))
             for i in range(3)]
    p = portfolio(works, tables=tables)
    r = plan(p)
    assert r["total_k"] == brute(p) and r["complete"]


@pytest.mark.parametrize("seed", range(8))
def test_every_plan_keeps_its_own_rules(seed):
    """Dates are met, nobody is booked twice, checks follow builds, and more people never make a plan worse."""
    rnd = random.Random(seed)
    works = [work(f"w{i}", rnd.randint(10, 99), (rnd.choice("ts"),), data_engineer=rnd.randint(0, 6),
                  ai_engineer=rnd.randint(1, 8), analyst=rnd.randint(0, 4), privacy=rnd.randint(0, 2) / 2,
                  due_week=rnd.randint(5, 13), running=rnd.random() < 0.3) for i in range(12)]
    tables = [Table(id="t", name="T", agreements=["open"]), Table(id="s", name="S", agreements=["open"], build_weeks=3)]
    p = portfolio(works, team={"data_engineer": 2.5, "ai_engineer": 2}, tables=tables)
    pl = Planner(p, extra="data_engineer")
    pl.prepare()
    r = plan(p)
    assert pl.worth(pl.best()) >= r["total_k"]
    assert all(w["used"] <= w["free"] for row in r["load"] for w in row["weeks"])
    for d, w in zip(r["decisions"], works, strict=True):
        if d["live_week"]:
            assert d["live_week"] <= w.due_week
            ends = {b["kind"]: b for b in d["bars"]}
            assert "check" not in ends or ends["check"]["from"] > ends["build"]["to"]
    booked = sum(sum(w["used"] for w in row["weeks"]) for row in r["load"])
    chosen = [w for w in works if w.id in r["chosen"]]
    shared = 3 if any(w.uses[0].table == "s" for w in chosen) else 0
    assert booked == pytest.approx(sum(sum(w.effort.values()) for w in chosen) + shared)

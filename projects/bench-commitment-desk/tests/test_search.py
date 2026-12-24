import itertools
import random

from helpers import eng, job, pkg, plan

from benchdesk import schedule, search
from benchdesk.models import Plan


def carrier_plan(**kw):
    """Ann is Harbor's only spare hand: 120 h to do and exactly four weeks to do it."""
    return plan(
        [eng("Ann", lead="rating conversion"), eng("Bo", lead="conversion")],
        [job("harbor", [pkg("load", 120, "Ann", skill="conversion", started=True)], date_type="renewal",
             notice_days=45, miss_cost=50_000)],
        [job("proof", [pkg("rate", 30, skill="rating")], due="2027-01-22", kind="presales", value=100_000,
             requested_owner="Ann", **kw)])


def by_key(answer):
    return {o["key"]: o for o in answer["options"]}


def test_as_asked_breaks_the_renewal_and_the_recommendation_does_not():
    a = search.answer(carrier_plan(), "proof")
    o = by_key(a)
    assert o["asked"]["on_time"] and [b["id"] for b in o["asked"]["broken"]] == ["harbor"]
    assert o["asked"]["added_cost"] == 50_000
    # Bo takes the load over: 120 + 8 h handover = 128 h, five weeks. Too late, so that swap is no way out.
    # Ann cannot do both either: 30 h of rating leaves 90 h of load by week 4.
    assert not o["best"]["on_time"] and not o["best"]["broken"]
    assert a["verdict"] == "later" and o["best"]["ask"]["finish_week"] == 5


def test_handing_over_unstarted_work_makes_it_a_yes():
    p = carrier_plan()
    p.committed[0].packages[0].started = False
    a = search.answer(p, "proof")
    best = by_key(a)["best"]
    assert a["verdict"] == "yes_if" and best["on_time"] and not best["broken"]
    assert [c["text"] for c in best["changes"]] == ["Harbor: load moves from Ann to Bo"]


def test_internal_work_is_paused_only_when_the_ask_is_worth_more():
    def p(value):
        return plan([eng("Ann")],
                    [job("tool", [pkg("x", 60, "Ann")], due="2027-01-15", date_type="target", kind="product",
                         miss_cost=4_000)],
                    [job("proof", [pkg("rate", 30)], due="2027-01-20", value=value)])
    a = search.answer(p(50_000), "proof")
    assert a["verdict"] == "yes_if" and [x["id"] for x in by_key(a)["best"]["slipped"]] == ["tool"]
    # Ann: proof in week 1, tool in weeks 2 and 3: one week late, 4,000.
    assert by_key(a)["best"]["added_cost"] == 4_000
    assert search.answer(p(3_000), "proof")["verdict"] == "not_worth"


def test_nobody_with_the_skill_is_a_no_with_the_reason():
    p = carrier_plan()
    p.asks[0].packages[0].skill = "claims"
    a = search.answer(p, "proof")
    assert a["verdict"] == "no" and a["options"] == [] and "claims" in a["headline"]


def test_nobody_moves_option_never_touches_existing_work():
    p = carrier_plan()
    before = {g["id"]: g["finish_week"] for g in schedule.run(p)["engagements"]}
    after = by_key(search.answer(p, "proof"))["behind"]
    assert {g["id"]: g["finish_week"] for g in after["schedule"]["engagements"] if g["id"] in before} == before


def test_a_breaking_plan_needs_each_customers_agreement():
    p = carrier_plan()
    try:
        search.commit(p, "proof", "asked", [])
    except search.NeedsAgreement as e:
        assert e.customers == ["Harbor"]
    else:
        raise AssertionError("committed without agreement")
    done = search.commit(p, "proof", "asked", ["harbor"])
    assert not done.asks and str(done.committed[0].due) == "2027-05-01"
    assert schedule.run(done)["broken"] == 0


def test_someone_out_breaks_a_date_and_repair_recovers_it():
    p = plan([eng("Ann"), eng("Bo", learning="rating", lead="billing")],
             [job("harbor", [pkg("a", 60, "Ann"), pkg("b", 40, "Ann")], date_type="renewal", notice_days=45)])
    assert schedule.run(p)["broken"] == 0  # 100 h of 120
    p.engineers[0].out_weeks = [1]  # 90 h left before the date
    assert schedule.run(p)["broken"] == 1
    r = search.repair(p)
    # Bo learns: 'a' takes 90 h, or 'b' 60 h. Either works; one change is enough.
    assert r["fixed"] and len(r["changes"]) == 1
    assert schedule.run(Plan.model_validate(r["plan"]))["broken"] == 0


def test_repair_that_cannot_work_says_which_date_to_renegotiate():
    p = plan([eng("Ann", out=[1])], [job("harbor", [pkg("a", 110, "Ann")], date_type="renewal", notice_days=45)])
    r = search.repair(p)
    assert not r["fixed"] and r["still_broken"][0]["label"] == "Harbor"
    assert str(r["still_broken"][0]["lands_on"]) == "2027-05-01"


def test_what_would_make_it_a_yes():
    found = search.unlock(carrier_plan(), "proof")["levers"]
    kinds = {x["kind"] for x in found}
    # A rating contractor from week 3 has 30 h by Friday 22 January.
    assert "contractor" in kinds
    # Nobody is learning rating, so training is no way out and must not be offered.
    assert "train" not in kinds


def test_best_set_beats_taking_the_biggest_first():
    p = plan([eng("Ann")], [], [
        job("big", [pkg("x", 60)], due="2027-01-15", value=100_000),
        job("s1", [pkg("x", 30)], due="2027-01-08", value=70_000),
        job("s2", [pkg("x", 30)], due="2027-01-15", value=60_000)])
    b = search.best_set(p)
    assert sorted(b["take"]) == ["s1", "s2"] and b["value"] == 130_000


def test_search_matches_brute_force_on_small_benches():
    """With two existing packages, two changes cover every possible reassignment, so nothing may beat the search."""
    rnd = random.Random(7)
    for _ in range(60):
        people = [eng(n, lead=rnd.choice(["rating", "rating billing"]), learning="billing", hours=rnd.choice([20, 30]))
                  for n in ("Ann", "Bo", "Cy")]
        work = [job(n, [pkg("x", rnd.choice([30, 60, 90]), rnd.choice(["Ann", "Bo", "Cy"]))],
                    due=rnd.choice(["2027-01-15", "2027-01-22", "2027-01-29"])) for n in ("a", "b")]
        p = plan(people, work, [job("ask", [pkg("x", rnd.choice([30, 60]), skill="billing")], due="2027-01-22")])
        base = {g["id"]: g["windows_late"] for g in schedule.run(p)["engagements"]}
        possible = False
        for owners in itertools.product(("Ann", "Bo", "Cy"), repeat=3):
            for place in ("date", "front", "paused"):
                q = p.model_copy(deep=True)
                q.asks = []
                ask = p.asks[0].model_copy(deep=True)
                ask.place = place
                q.committed.append(ask)
                for g, o in zip(q.committed, owners, strict=True):
                    g.packages[0].owner = o
                s = {g["id"]: g["windows_late"] for g in schedule.run(q)["engagements"]}
                possible |= s["ask"] == 0 and all(s[k] <= v for k, v in base.items())
        assert by_key(search.answer(p, "ask"))["best"]["on_time"] == possible


def test_a_committed_plan_runs_exactly_as_it_was_shown():
    rnd = random.Random(3)
    for _ in range(80):
        people = [eng(n, lead=rnd.choice(["rating", "billing", "rating billing"]), learning="rating billing",
                      hours=rnd.choice([20, 30])) for n in ("Ann", "Bo")]
        work = [job(n, [pkg("x", rnd.choice([30, 60]), rnd.choice(["Ann", "Bo"]), started=True)],
                    due=rnd.choice(["2027-02-15", "2027-03-01", "2027-04-01"]), date_type=rnd.choice(["fixed", "renewal"]),
                    notice_days=20) for n in ("a", "b", "c")]
        p = plan(people, work, [job("ask", [pkg("x", 60), pkg("y", 30, skill="billing", after=["x"])],
                                    due="2027-01-22")])
        for o in search.answer(p, "ask")["options"]:
            done = search.commit(p, "ask", o["key"], ["a", "b", "c"])
            shown = [(g["id"], g["finish"]) for g in o["schedule"]["engagements"]]
            real = schedule.run(done)
            assert [(g["id"], g["finish"]) for g in real["engagements"]] == shown
            assert real["broken"] <= schedule.run(p)["broken"]

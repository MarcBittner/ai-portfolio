"""Expected values worked out by hand; the sums are in the comments."""
import math

import pytest

from modelswitch import rules
from modelswitch.rules import Case, Settings, TaskRule


def cases(n, reads, new_critical=0, live_critical=0, new_minor=0, live_minor=0, live_cost=0.10, new_cost=0.01, secs=1.0):
    """n judged cases, the first `reads` read by a nurse; errors that count as critical sit at the front of the reads,
    small errors at the end where nobody has read."""
    out = []
    for i in range(n):
        live = "minor" if n - live_minor <= i else "ok"
        new = "minor" if n - live_minor - new_minor <= i < n - live_minor else "ok"
        nurse_live = nurse_new = None
        if i < reads:
            nurse_live = "critical" if i < live_critical else live
            nurse_new = "critical" if i < new_critical else new
        out.append(Case(f"c{i}", live, new, nurse_live, nurse_new, 1.0, secs, live_cost, new_cost))
    return out


def settings(**kw):
    rule = TaskRule(limit=kw.pop("limit", 2), max_seconds=kw.pop("max_seconds", 5), contract=kw.pop("contract", True),
                    by_hand_minutes=6)
    return Settings(tasks={"T": rule}, volumes={"T|G": kw.pop("volume", 10_000)}, **kw)


def judge(cs, **kw):
    return rules.assess("T|G", cs, settings(**kw))


# 0.98^148 = 0.0503 and 0.98^149 = 0.0493, so 149 clean reads are the first that rule out 2 in 100.
# 0.97^98 = 0.0505 and 0.97^99 = 0.0490. 0.95^58 = 0.0510 and 0.95^59 = 0.0485.
@pytest.mark.parametrize("limit,n", [(0.02, 149), (0.03, 99), (0.05, 59)])
def test_clean_reads_needed(limit, n):
    assert rules.reads_needed(0, limit) == n


def test_one_error_costs_many_more_reads():
    # 0.98^n + n*0.02*0.98^(n-1): n=235 gives 0.0502, n=236 gives 0.0494
    def tail(n):
        return 0.98**n + n * 0.02 * 0.98 ** (n - 1)

    assert tail(235) > 0.05 >= tail(236)
    assert rules.reads_needed(1, 0.02) == 236


def test_bounds_match_the_closed_forms():
    assert rules.upper(0, 100) == pytest.approx(1 - 0.05 ** (1 / 100), abs=1e-6)
    assert rules.lower(100, 100) == pytest.approx(0.05 ** (1 / 100), abs=1e-6)
    assert rules.lower(0, 100) == 0 and rules.upper(5, 5) == 1 and rules.upper(0, 0) == 1


def test_paired_bound_uses_only_cases_where_the_two_differ():
    # 18 cases only the live one got right, 7 only the new one, 400 in all.
    # cells + 0.5: 18.5 and 7.5, N 402. d = -11/402 = -0.02736. se = sqrt(26 - 121/402)/402 = 0.012611
    # lower = -0.02736 - 1.6449*0.012611 = -0.0481
    assert rules.paired_lower(18, 7, 400) == pytest.approx(-0.0481, abs=1e-4)


def test_clean_chance():
    # half an error added to each side: (9.5/11)*(10.5/12) with 0 errors in 10 minus the prior: (10.5/11)*(11.5/12)
    assert rules.clean_chance(0, 10, 2) == pytest.approx(10.5 / 11 * 11.5 / 12)
    assert rules.clean_chance(3, 10, 0) == 1


def test_wrong_clear_chance_counts_every_look():
    # Up to 149 reads there is one way through: none wrong.
    assert rules.wrong_clear(0.02, 149) == pytest.approx(0.98**149)
    # Up to 236 also: exactly one wrong in the first 149 and none in the 87 after it.
    extra = 149 * 0.02 * 0.98**148 * 0.98**87
    assert rules.wrong_clear(0.02, 236) == pytest.approx(0.98**149 + extra)


def test_wrong_clear_chance_looks_exactly_when_the_bound_passes():
    alive, cleared = {0: 1.0}, 0.0
    for n in range(1, 401):
        step = {}
        for c, p in alive.items():
            step[c] = step.get(c, 0) + p * 0.97
            step[c + 1] = step.get(c + 1, 0) + p * 0.03
        cleared += sum(p for c, p in step.items() if rules.reads_needed(c, 0.03) <= n)
        alive = {c: p for c, p in step.items() if rules.reads_needed(c, 0.03) > n}
    assert rules.wrong_clear(0.03, 400) == pytest.approx(cleared)


def test_switch_when_everything_passes():
    r = judge(cases(400, 149))
    assert r["call"] == "switch"
    # 10,000 a month at 9 cents less
    assert r["money"]["net"] == pytest.approx(900)


def test_one_read_short_is_not_a_switch():
    r = judge(cases(400, 148))
    assert (r["call"], r["short"]) == ("read", 1)


def test_an_error_the_set_can_no_longer_outweigh_keeps_the_live_model():
    # 3 errors at 2% need 386 reads
    assert rules.reads_needed(3, 0.02) == 386
    assert judge(cases(385, 120, new_critical=3))["call"] == "keep"
    assert judge(cases(386, 120, new_critical=3))["call"] == "read"


def test_a_judge_flag_nobody_read_holds_the_switch():
    cs = cases(400, 149)
    cs[200] = cs[200]._replace(new_judge="critical")
    r = judge(cs)
    assert (r["call"], r["short"], r["new"]["open_flags"]) == ("read", 1, 1)
    cs[200] = cs[200]._replace(live_nurse="ok", new_nurse="ok")
    assert judge(cs)["call"] == "switch"
    cs[200] = cs[200]._replace(new_nurse="critical")
    # Now 1 error in 150, and 236 are needed.
    assert (judge(cs)["call"], judge(cs)["short"]) == ("read", 86)


def test_a_cleared_flag_is_no_proof_because_the_judge_picked_it():
    cs = cases(400, 149)
    cs[0] = cs[0]._replace(new_judge="critical")
    assert (judge(cs)["new"]["proof"], judge(cs)["short"]) == (148, 1)


def test_quality_drop_blocks_even_with_clean_reads():
    r = judge(cases(400, 149, new_minor=40))
    assert r["call"] == "keep" and r["blocker"] == "quality"
    assert judge(cases(400, 149, new_minor=40), margin=20, fix_minutes=0)["call"] == "switch"


def test_cheaper_model_that_costs_more_in_nurse_time():
    # 11 of 400 worse = 2.75 points. 10,000 * 0.0275 * 3 min / 60 * $48 = $660. Saving $900 -> net $240.
    cs = cases(400, 149, new_minor=11)
    r = judge(cs)
    assert r["money"]["fixing"] == pytest.approx(660) and r["money"]["net"] == pytest.approx(240)
    assert r["call"] == "switch"
    # At 5 minutes a fix it is $1,100 and the switch loses $200.
    r = judge(cs, fix_minutes=5)
    assert r["money"]["net"] == pytest.approx(-200)
    assert (r["call"], r["blocker"]) == ("keep", "money")


def test_contract_and_speed_block():
    assert judge(cases(400, 149), contract=False)["blocker"] == "contract"
    assert judge(cases(400, 149, secs=9.0))["blocker"] == "speed"


def test_live_model_over_the_limit_goes_to_a_person():
    # 9 in 120 is 7.5%; the 95% lower bound is about 4%, above the 2% limit.
    assert 0.035 < rules.lower(9, 120) < 0.045
    r = judge(cases(300, 120, new_critical=5, live_critical=9))
    assert r["call"] == "person"
    # 10,000 a month * 6 minutes = 1,000 hours
    assert r["person_hours"] == pytest.approx(1000)
    # A cleared new model is the better way out, even when it saves nothing.
    r = judge(cases(400, 149, live_critical=11, new_cost=0.2))
    assert r["call"] == "switch"


def test_p95_is_the_nearest_rank():
    assert rules.p95(list(range(1, 101))) == 95
    assert rules.p95([7]) == 7


def test_estimate_does_not_let_flagged_reads_inflate_the_rate():
    # 200 cases. 10 flagged, all read, 4 truly critical. 90 of the other 190 read, 1 critical.
    # (4 + 1/90*190) / 200 = 0.03056, not 5/100.
    cs = []
    for i in range(200):
        flagged = i < 10
        read = i < 100
        bad = i < 4 or i == 50
        cs.append(Case(f"c{i}", "ok", "critical" if flagged else "ok", "ok" if read else None,
                       ("critical" if bad else "ok") if read else None, 1, 1, 0.1, 0.01))
    assert judge(cs)["new"]["estimate"] == pytest.approx((4 + 190 / 90) / 200)


def cell(cid, short, value):
    return {"id": cid, "call": "read", "short": short, "gain": value, "chance": 1.0}


def test_plan_closes_whole_groups_and_beats_an_even_split():
    # 20 hours at 8 minutes is 150 reads. Every pair of 39, 59 and 59 fits, all three (157) do not.
    cells = [cell("a", 39, 100), cell("b", 59, 50), cell("c", 59, 40), cell("d", 86, -5)]
    p = rules.plan(cells, Settings(tasks={}, volumes={}))
    assert p["capacity"] == 150 and [x["id"] for x in p["picks"]] == ["a", "b"] and p["left"] == 52
    assert p["even"] == {"groups": 4, "each": 37, "closed": 0}
    p = rules.plan(cells, Settings(tasks={}, volumes={}, hours=21))
    assert [x["id"] for x in p["picks"]] == ["a", "b", "c"]


def test_plan_is_not_greedy():
    # 100 reads. The best single pick (60 reads, 70) blocks the best pair (50 + 50, 100).
    cells = [cell("a", 60, 70), cell("b", 50, 50), cell("c", 50, 50)]
    p = rules.plan(cells, Settings(tasks={}, volumes={}, hours=10, read_minutes=6))
    assert [x["id"] for x in p["picks"]] == ["b", "c"]


def test_plan_with_no_hours():
    p = rules.plan([cell("a", 10, 5)], Settings(tasks={}, volumes={}, hours=0))
    assert p["picks"] == [] and p["left"] == 0


def test_bounds_stay_finite():
    for c, n in [(0, 1), (1, 1), (5000, 5000), (0, 5000)]:
        assert 0 <= rules.lower(c, n) <= rules.upper(c, n) <= 1 and math.isfinite(rules.upper(c, n))

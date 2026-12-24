from dataclasses import replace
from datetime import datetime

import pytest
from worlds import svc, world

from surge.model import Wave
from surge.plan import decision_days, make_plan, start_by
from surge.simulate import simulate

KICK = 19 * 60
MON, TUE, WED, THU, FRI = range(5)


def kinds(plan):
    return sorted(c.id for c in plan.changes)


def tight(**kw):
    """20 pods of a service the fans need, 20 of one they can miss, 20 of a batch job, and room for 40."""
    return world(svc("shop", min=20, max=20), svc("extras", min=20, max=20, cls="standard", priority=500, per_pod=75),
                 svc("render", signal=None, cls="can-wait", priority=1, min=20, max=20, slo=None),
                 nodes=(10, 100), quota=40, **kw)


def test_five_working_days_and_the_deadlines_worked_out_on_a_calendar():
    w = world(svc())
    days = decision_days(w)
    assert [d.strftime("%a %d %H") for d in days] == ["Mon 01 09", "Tue 02 09", "Wed 03 09", "Thu 04 09", "Fri 05 09"]
    # First kickoff Friday 19:00, frozen six hours before: 13:00.
    assert start_by(w, "quota") == datetime(2027, 11, 2, 13, tzinfo=days[0].tzinfo)
    assert start_by(w, "autoscaling") == datetime(2027, 11, 5, 11, tzinfo=days[0].tzinfo)


def test_a_saturday_game_counts_working_days_only():
    from datetime import date
    w = replace(world(svc()), day=date(2027, 11, 6))
    assert decision_days(w)[-1].strftime("%a %d") == "Fri 05"
    assert start_by(w, "pool").strftime("%a %d") == "Thu 04"  # and it lands on Friday


def test_nothing_to_fix_means_no_changes():
    assert make_plan(world(svc(min=15))).changes == []


def test_floor_is_the_smallest_that_holds():
    w = world(svc(min=2, max=40, ready_s=240), nodes=(1, 100))
    assert simulate(w)["shop"].bad_minutes > 0
    plan = make_plan(w)
    assert kinds(plan) == ["prewarm:shop"]
    assert simulate(plan.world)["shop"].bad_minutes == 0
    s = plan.world.service("shop")
    f = s.floors[0]
    one_less = replace(s, floors=(replace(f, replicas=f.replicas - 1),))
    assert simulate(replace(plan.world, services=(one_less,)))["shop"].bad_minutes > 0
    assert f.end <= KICK + 30  # the autoscaler has the rest of the evening


def test_maximum_is_raised_to_what_the_peak_needs():
    plan = make_plan(world(svc(min=10, max=10)))
    assert plan.world.service("shop").max == 15
    assert simulate(plan.world)["shop"].bad_minutes == 0


def test_headroom_is_added_on_top():
    assert make_plan(world(svc(min=10, max=10), headroom=0.2)).world.service("shop").max == 18


def test_raising_a_maximum_that_would_break_the_database_also_shrinks_the_pool():
    # 15 pods x 20 connections is 300, the database takes 200, and 12 a pod is enough: 180.
    w = world(svc(min=10, max=10, db="t", pool=20, pool_needed=12), dbs=[("t", 200, 5000)])
    plan = make_plan(w)
    assert {"max:shop", "pool:shop"} <= set(kinds(plan))
    assert plan.world.service("shop").pool == 12
    assert simulate(plan.world)["shop"].bad_minutes == 0
    # Raising the maximum alone is the mistake: the extra pods never get a connection.
    only_max = replace(w, services=(replace(w.services[0], max=15),))
    assert simulate(only_max)["shop"].bad_minutes == simulate(w)["shop"].bad_minutes


def test_without_the_pool_change_the_database_limit_is_raised():
    w = world(svc(min=10, max=10, db="t", pool=20, pool_needed=12), dbs=[("t", 200, 5000)])
    plan = make_plan(w, refused={"pool:shop"})
    assert "db-connections:t" in kinds(plan)
    assert plan.world.databases[0].max_connections == 300
    late = make_plan(w, day=THU, refused={"pool:shop"})  # a reboot needs two working days
    assert "db-connections:t" not in kinds(late)
    assert any(d.id == "db-connections:t" and d.reason == "late" for d in late.closed)


def test_the_day_decides_between_quota_and_pausing():
    monday = make_plan(tight(), day=MON)
    assert kinds(monday) == ["quota:account"]
    assert monday.world.cluster.quota >= 60
    thursday = make_plan(tight(), day=THU)
    assert kinds(thursday) == ["pause:render"]
    assert any(d.id == "quota:account" and d.reason == "late" for d in thursday.closed)
    for p in (monday, thursday):
        n = simulate(p.world)
        assert n["shop"].bad_minutes == n["extras"].bad_minutes == 0


def test_with_no_way_out_the_most_important_service_is_protected():
    w = world(svc("shop", min=2, max=40), svc("extras", min=2, max=40, cls="standard", priority=500),
              nodes=(1, 100), quota=20)
    before = simulate(w)
    assert before["shop"].bad_minutes > 0
    plan = make_plan(w, day=THU)
    n = simulate(plan.world)
    assert n["shop"].bad_minutes == 0
    assert n["extras"].bad_minutes > 0


def test_error_budget_can_be_spent_where_policy_allows_it():
    w = world(svc(min=2, max=40, ready_s=240), nodes=(1, 100))
    strict = make_plan(w).world.service("shop").floors[0].replicas
    loose_world = replace(w, policy=replace(w.policy, spend_share={"critical": 0.2}))  # 0.2 x 40.3 = 8 minutes
    loose = make_plan(loose_world)
    left = loose.world.service("shop").floors
    assert not left or left[0].replicas < strict
    assert 0 < simulate(loose.world)["shop"].bad_minutes <= 8.1


def test_every_change_in_a_plan_is_needed():
    plan = make_plan(tight(), day=THU)
    for c in plan.changes:
        assert c.if_skipped["bad"] > 0, c.id


def test_refusing_everything_leaves_the_files_alone():
    plan = make_plan(tight(), day=THU, refused={"pause:render"})
    assert "pause:render" not in kinds(plan)
    assert any(d.id == "pause:render" and d.reason == "refused" for d in plan.closed)


@pytest.mark.parametrize("gap", [30, 60, 180])
def test_later_waves_hold_too(gap):
    waves = (Wave(KICK, "", 1, 1500, 0), Wave(KICK + gap, "", 1, 4000, 0))
    plan = make_plan(world(svc(min=2, max=80, ready_s=240), nodes=(1, 100), waves=waves))
    assert simulate(plan.world)["shop"].bad_minutes == 0

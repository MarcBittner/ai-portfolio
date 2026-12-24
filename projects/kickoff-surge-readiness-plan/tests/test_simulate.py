from dataclasses import replace
from itertools import pairwise

import pytest
from worlds import svc, world

from surge.demand import demand
from surge.model import Floor, Rate, Wave
from surge.simulate import simulate

KICK = 19 * 60


def test_demand_curves_match_paper():
    w = (Wave(KICK, "", 10, 1500, 7500),)
    assert demand("viewers", w, KICK - 10) == 0
    assert demand("viewers", w, KICK - 5) == pytest.approx(500)
    assert demand("viewers", w, KICK + 60) == 1500
    assert demand("viewers", w, KICK + 165) == 0
    assert demand("starts", w, KICK) == pytest.approx(100)  # 1,500 people in 15 minutes
    assert demand("starts", w, KICK + 30) == 0
    assert demand("games", w, KICK - 20) == pytest.approx(5)
    # Sales rise from -60 to -10 and fall to zero at +15, so the peak is total * 2 / 75.
    assert demand("tickets", w, KICK - 10) == pytest.approx(200)
    assert demand("scans", w, KICK - 5) == pytest.approx(250)  # total * 2 / 60
    assert demand("viewers", w, KICK + 60, turnout=1.2) == pytest.approx(1800)


@pytest.mark.parametrize("signal,total", [("tickets", 7500), ("scans", 7500), ("starts", 1500)])
def test_per_minute_curves_add_up_to_the_people_who_come(signal, total):
    w = (Wave(KICK, "", 10, 1500, 7500),)
    area = sum(demand(signal, w, KICK - 70 + i / 4) for i in range(4 * 100)) / 4
    assert area == pytest.approx(total, rel=0.02)


def test_enough_ready_pods_means_no_bad_minute():
    r = simulate(world(svc(min=15)))
    assert r["shop"].bad_minutes == 0


def test_a_fixed_floor_is_short_for_exactly_the_minutes_above_it():
    # 10 pods carry 1,000. Demand passes 1,000 at 19:00 and is back under it a third of the way
    # through the 15-minute goodbye (21:30 to 21:45), at 21:35.
    r = simulate(world(svc(min=10, max=10)))["shop"]
    assert r.bad_minutes == pytest.approx(155, abs=0.5)
    assert r.first_bad == pytest.approx(KICK, abs=0.5)
    assert r.cause == "max"
    # Turned away: 500 at worst.
    assert r.worst_short == pytest.approx(500, abs=1)


def test_the_autoscaler_cannot_see_the_people_it_turns_away():
    # 2 pods ready, target 50%, CPU tops out at 100%: whatever the queue, the next ask is 4 pods.
    late = Wave(KICK, "", 1, 100_000, 0)
    r = simulate(world(svc(min=2, max=1000, ready_s=300), waves=(late,)))["shop"]
    first = next(t.replicas for t in r.timeline if t.replicas > 2)
    assert first <= 4
    at = {t.minute: t.replicas for t in r.timeline}
    assert at[KICK - 6] == 4  # still waiting for the first new pods, five minutes after asking


def test_new_pods_wait_for_a_node_and_then_for_the_image():
    # 2 pods fill the only node (2 x 2 vCPU). A new pod needs a node (120 s) and its own start (60 s).
    s = svc(min=2, max=50, cpu=2000)
    r = simulate(world(s, nodes=(1, 100)))["shop"]
    asked = next(t.minute for t in r.timeline if t.replicas > 2)
    ready = next(t.minute for t in r.timeline if t.ready > 2)
    assert 3 <= ready - asked <= 4


def test_scale_up_rate_limit_is_respected():
    s = svc(min=2, max=50, rates=(Rate("Pods", 1, 60),))
    line = simulate(world(s))["shop"].timeline
    assert all(b.replicas - a.replicas <= 1 for a, b in pairwise(line))


def test_scheduled_floor_is_ready_before_the_wave():
    s = svc(min=2, max=15, floors=(Floor(KICK - 30, KICK + 15, 15),))
    r = simulate(world(s))["shop"]
    assert r.bad_minutes == 0
    at = {t.minute: t.ready for t in r.timeline}
    assert at[KICK - 40] == 2 and at[KICK - 10] == 15


def test_pods_without_a_database_connection_never_serve():
    # 100 connections, 20 a pod: five pods work, whatever the autoscaler asks for.
    s = svc(min=15, max=15, db="tickets", pool=20)
    r = simulate(world(s, dbs=[("tickets", 100, 5000)]))["shop"]
    assert max(t.ready for t in r.timeline) == 5
    assert r.cause == "db"


def test_more_pods_at_one_service_can_starve_another_on_the_same_database():
    a = svc("scan", min=5, max=5, db="t", pool=10, per_pod=300)
    b = svc("shop", min=5, max=5, db="t", pool=10, per_pod=300, priority=500)
    assert simulate(world(a, b, dbs=[("t", 100, 5000)]))["shop"].bad_minutes == 0
    more = svc("scan", min=10, max=10, db="t", pool=10, per_pod=300)
    assert simulate(world(more, b, dbs=[("t", 100, 5000)]))["shop"].bad_minutes > 100


def test_account_quota_stops_nodes_and_priority_decides_who_gets_them():
    # Quota 40 vCPU is 10 nodes of 4, so 40 pods of 1 vCPU for two services that want 30 each.
    a = svc("first", min=30, max=30)
    b = svc("second", min=30, max=30, priority=500, per_pod=60)
    r = simulate(world(a, b, nodes=(1, 100), quota=40))
    assert r["first"].bad_minutes == 0
    assert max(t.ready for t in r["second"].timeline) == 10
    assert r["second"].cause == "quota"
    assert simulate(world(a, b, nodes=(1, 10), quota=4000))["second"].cause == "node-max"


def test_batch_pods_hold_their_nodes_unless_the_priority_class_may_evict_them():
    batch = svc("render", signal=None, cls="can-wait", priority=1, min=30, max=30, slo=None)
    shop = svc(min=15, max=15)
    kept = simulate(world(shop, batch, nodes=(1, 100), quota=40))
    assert max(t.ready for t in kept["shop"].timeline) == 10
    moved = simulate(world(replace(shop, preempts=True), batch, nodes=(1, 100), quota=40))
    assert moved["shop"].bad_minutes == 0
    assert max(t.ready for t in moved["render"].timeline[5:]) == 25


def test_cost_is_node_hours_times_the_rate():
    # 10 pods of 4 vCPU hold 10 nodes all evening.
    w = world(svc(min=10, max=10, cpu=4000, per_pod=1000), nodes=(10, 10))
    r = simulate(w)
    assert r.cost == pytest.approx(r.hours * 10 * 4 * 0.05, rel=0.01)


def test_paused_service_releases_its_nodes():
    batch = svc("render", signal=None, cls="can-wait", priority=1, min=40, max=40, slo=None)
    busy = simulate(world(svc(min=15), batch, nodes=(1, 100)))
    idle = simulate(world(svc(min=15), replace(batch, paused=True), nodes=(1, 100)))
    assert idle.cost < busy.cost
    assert idle["render"].bad_minutes == 0

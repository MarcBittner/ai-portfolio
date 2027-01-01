from dataclasses import replace

import pytest
from helpers import PARAMS, three_brokers

from noderoll.explain import check
from noderoll.model import Broker, Partition, Pdb
from noderoll.roll import simulate, smallest_fix


def run(cluster, params=PARAMS, levers=(), order=("node-0", "node-1", "node-2")):
    return simulate(cluster, params, frozenset(levers), order)


def evictions(r):
    return {e.broker: e.t for e in r.events if e.kind in ("evict", "kill")}


def test_a_budget_that_counts_ready_pods_lets_the_second_broker_go_too_early():
    r = run(three_brokers())
    # 0 goes at 0, is Ready at 100, so 1 goes at 100 although 0 needs until 200 to catch up.
    assert evictions(r) == {0: 0, 1: 100, 2: 200}
    # 100-200: 0 behind, 1 down. 200-300: 1 behind, 2 down. One in-sync copy left, two needed.
    assert r.topics["events"].refused_s == pytest.approx(200)
    assert r.refused_mb == pytest.approx(2000)
    assert r.topics["events"].offline_s == 0
    assert r.in_sync_at == pytest.approx(400)


def test_waiting_for_in_sync_replicas_stops_the_refusals():
    r = run(three_brokers(), levers=["wait_isr"])
    assert evictions(r) == {0: 0, 1: 200, 2: 400}
    assert r.refused_mb == 0
    assert r.failed == []


def test_waiting_inside_a_parallel_update_runs_into_the_fifteen_minute_limit():
    # 12 MB/s leaves 2 for the backlog: 1000 / 2 = 500 s, a cycle of 600 s. Broker 2 would go at 1200.
    slow = replace(PARAMS, catchup_mbps=12)
    r = run(three_brokers(), slow, ["wait_isr"])
    assert evictions(r) == {0: 0, 1: 600}
    assert [(f.group, f.t) for f in r.failed] == [("grp-2", 900)]
    assert r.refused_mb == 0


def test_one_group_at_a_time_starts_the_clock_after_the_wait():
    slow = replace(PARAMS, catchup_mbps=12)
    r = run(three_brokers(), slow, ["wait_isr", "serial"])
    assert evictions(r) == {0: 0, 1: 600, 2: 1200}
    assert r.failed == [] and r.refused_mb == 0
    assert r.in_sync_at == pytest.approx(1800)


def test_force_turns_the_failed_update_into_refused_writes():
    slow = replace(PARAMS, catchup_mbps=12)
    r = run(three_brokers(force=True), slow, ["wait_isr"])
    # Killed at 900 while broker 1 (back at 700, 1000 MB behind) catches up until 1200.
    assert evictions(r)[2] == 900
    assert r.topics["events"].refused_s == pytest.approx(300)


def test_without_a_budget_all_three_go_at_once_and_the_partition_is_offline():
    r = run(three_brokers(pdb=None))
    assert evictions(r) == {0: 0, 1: 0, 2: 0}
    assert r.topics["events"].offline_s == pytest.approx(100)


def test_the_last_in_sync_copy_keeps_the_partition_offline_until_it_is_back():
    # Catch-up 1000 / 2.5 = 400 s. 0 and 1 are behind when 2, the last in-sync copy, goes at 200.
    r = run(three_brokers(), replace(PARAMS, catchup_mbps=12.5))
    assert evictions(r) == {0: 0, 1: 100, 2: 200}
    # Offline 200-300. Refused from 100 until 0 has caught up at 500.
    assert r.topics["events"].offline_s == pytest.approx(100)
    assert r.topics["events"].refused_s == pytest.approx(400)


def test_two_copies_with_two_required_cannot_lose_a_broker():
    c = three_brokers([Partition("pair", 0, (0, 1), (0, 1), 2)])
    r = run(c, levers=["wait_isr", "serial"])
    assert r.topics["pair"].refused_s == pytest.approx(400)
    fixed = run(c, levers=["wait_isr", "serial", "fix_topics"])
    assert fixed.topics["pair"].refused_s == 0


def test_a_broker_that_takes_in_less_than_new_data_never_catches_up():
    r = run(three_brokers(), replace(PARAMS, catchup_mbps=10), ["wait_isr", "serial"])
    assert r.in_sync_at is None
    assert evictions(r) == {0: 0}
    assert check(three_brokers(), replace(PARAMS, catchup_mbps=10), frozenset(["wait_isr", "serial"]))["verdict"] == "hold"


def test_two_budgets_on_one_pod_block_its_eviction():
    c = three_brokers()
    c.pdbs.append(Pdb("extra", "minAvailable", 1))
    c.brokers[0] = replace(c.brokers[0], pdbs=("kafka", "extra"))
    r = run(c)
    assert 0 not in evictions(r)
    assert [f.group for f in r.failed] == ["grp-0"]


@pytest.mark.parametrize("pdb,allowed", [
    (Pdb("p", "maxUnavailable", 1), 1), (Pdb("p", "maxUnavailable", 0), 0),
    (Pdb("p", "minAvailable", 2), 1), (Pdb("p", "minAvailable", "100%"), 0),
    (Pdb("p", "maxUnavailable", "34%"), 2), (Pdb("p", "minAvailable", "50%"), 1),
])
def test_disruptions_allowed_as_kubernetes_counts_them(pdb, allowed):
    # Percentages round up, so 34% of 3 pods is 2 and 50% of 3 pods is 2 that must stay.
    assert pdb.allowed(healthy=3, expected=3) == allowed


def test_replacing_a_group_ignores_the_budget_after_five_minutes():
    c = three_brokers()
    c.groups = [replace(c.groups[0], action="replace")]
    for i in (1, 2):
        c.brokers[i] = replace(c.brokers[i], node="node-0b", group="grp-0")
    r = simulate(c, PARAMS, frozenset(["wait_isr"]), ("node-0", "node-0b"))
    # Broker 0 leaves and has no node to return to until the group is deleted and built again.
    assert evictions(r) == {0: 0, 1: 300, 2: 300}
    # Gone at 340, 180 s for new nodes, 60 s to start: back at 580.
    assert r.topics["events"].offline_s == pytest.approx(280)


def test_a_volume_tied_to_its_host_leaves_the_broker_without_a_home():
    c = three_brokers()
    c.brokers[1] = replace(c.brokers[1], local_volume=True)
    r = run(c)
    assert r.stuck == [1]
    assert check(c, PARAMS, frozenset())["verdict"] == "hold"


def test_minimal_strategy_waits_for_a_new_node_before_the_broker_returns():
    r = run(three_brokers(strategy="MINIMAL"))
    # Out by 40, 60 s wait, 180 s for the node, 60 s to start.
    assert evictions(r)[1] == pytest.approx(340)


def test_two_brokers_on_one_node_wait_for_each_other():
    c = three_brokers()
    c.brokers[1] = Broker(1, "kafka-1", "node-0", "grp-0", "a", pdbs=("kafka",))
    r = simulate(c, PARAMS, frozenset(["wait_isr", "serial"]), ("node-0", "node-2"))
    assert evictions(r) == {0: 0, 1: 200, 2: 400}


def test_a_copy_missing_before_the_start_is_a_reason_to_hold():
    c = three_brokers([Partition("events", 0, (0, 1, 2), (0, 1), 2)])
    out = check(c, PARAMS, frozenset(["wait_isr", "serial"]))
    assert out["verdict"] == "hold"
    assert "before the roll" in out["reasons"][0]["text"]


def test_a_short_refusal_is_a_cost_and_a_long_one_a_hold():
    c = three_brokers()
    # At 10% load: 1 MB/s, 100 MB behind, 100 / 19 = 5.3 s per overlap. Producers retry through that.
    low = check(c, replace(PARAMS, load_pct=10), frozenset())
    assert low["verdict"] == "cost"
    # At full load two overlaps of 100 s follow each other: 200 s is past a 120 s delivery timeout.
    assert check(c, PARAMS, frozenset())["verdict"] == "hold"
    # The same refusal is a cost for producers that keep trying for five minutes.
    assert check(c, replace(PARAMS, delivery_timeout_s=300), frozenset())["verdict"] == "cost"
    # Unless the month has no budget left: 2000 MB of 0.1% x 10 MB/s x 30 days = 25920 MB is 7.7%.
    spent = check(c, replace(PARAMS, delivery_timeout_s=300, budget_used_pct=95), frozenset())
    assert spent["verdict"] == "hold"
    assert spent["budget_pct"] == pytest.approx(7.716, abs=0.01)


def test_every_order_is_tried_and_the_worst_is_shown():
    out = check(three_brokers(), PARAMS, frozenset())
    assert out["orders"]["tried"] == 6 and out["orders"]["all"] is True


def test_the_smallest_fix_is_the_shortest_list_that_clears_the_roll():
    slow = replace(PARAMS, catchup_mbps=12)
    c = three_brokers([Partition("events", 0, (0, 1, 2), (0, 1, 2), 2), Partition("pair", 0, (0, 1), (0, 1), 2)], rate=5)
    # 0 and 1 hold both topics: 10 MB/s each.
    fix = smallest_fix(c, slow)
    assert set(fix["levers"]) == {"wait_isr", "serial", "fix_topics"}
    assert fix["verdict"] == "go"


def test_no_fix_is_offered_when_none_works():
    c = three_brokers()
    c.brokers[1] = replace(c.brokers[1], local_volume=True)
    assert smallest_fix(c, PARAMS) is None

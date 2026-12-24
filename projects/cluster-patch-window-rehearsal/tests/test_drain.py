"""Hand-worked drains. Patch and reboot 10 min, eviction grace 30 s, startup 60 s, drain timeout 10 min."""

import pytest
from build import app, budget, etcd, local_volume, node, pod

from patchwindow.cluster import Site
from patchwindow.drain import Settings, Sim


def sim(objects, **kw):
    return Sim(Site(objects), Settings(patch_min=10, timeout_min=10, **kw))


AB = [node("a"), node("b")]


def test_single_copy_is_down_while_its_replacement_starts():
    # Evicted at 0. The replacement starts on b at once and is Ready at 60. Old pod gone at 30, reboot ends at 630.
    s = sim([*AB, *app("api", ["a"])])
    step = s.step("a")
    assert step.problems == [{"kind": "down", "object": "ops/api", "seconds": 60, "cause": "single", "message": ""}]
    assert (step.start, step.drained, step.back, step.settled) == (0, 30, 630, 630)
    assert s.down("ops/api") == 60


def test_budget_that_allows_nothing_hangs_the_drain_until_its_timeout():
    s = sim([*AB, *app("link", ["a"]), budget("link", minAvailable=1)])
    step = s.step("a")
    assert step.state == "blocked" and step.settled == 600 and step.back is None
    assert step.problems[0]["object"] == "ops/link" and step.problems[0]["pods"] == ["ops/link-7c9d8f6b5-abcd0"]
    assert s.down("ops/link") == 0 and not s.nodes["a"].cordoned


def test_two_copies_on_one_node_go_down_together_unless_a_budget_staggers_them():
    both = [*AB, *app("tiles", ["a", "a"])]
    s = sim(both)
    assert s.step("a").problems[0]["cause"] == "same_node" and s.down("ops/tiles") == 60
    # First evicted at 0, its replacement Ready at 60, second evicted at 60 and gone at 90.
    s = sim([*both, budget("tiles", minAvailable=1)])
    step = s.step("a")
    assert step.problems == [] and step.drained == 90 and s.down("ops/tiles") == 0


def test_pod_with_a_local_volume_waits_for_its_node():
    # Gone at 30, recreated, unschedulable until the uncordon at 630, Ready at 690. Down from 0 to 690.
    s = sim([*AB, *app("db", ["a"], kind="StatefulSet", claim="data-db-0"), *local_volume("data-db-0", "a")])
    step = s.step("a")
    assert step.settled == 690 and s.down("ops/db") == 690
    assert step.problems[0]["cause"] == "pinned"
    assert "1 node(s) didn't match PersistentVolume's node affinity" in step.problems[0]["message"]


def test_no_room_elsewhere_keeps_the_service_down_through_the_reboot():
    objects = [*AB, *app("flow", ["a"], memory="6Gi"), *app("sim", ["b"], memory="6Gi")]
    s = sim(objects)
    step = s.step("a")
    assert s.down("ops/flow") == 690 and step.problems[0]["cause"] == "no_room"
    assert step.problems[0]["message"] == "0/2 nodes are available: 1 Insufficient memory, 1 node(s) were unschedulable."
    s = sim(objects)
    s.apply([{"op": "scale", "id": "ops/sim", "to": 0}])
    s.step("a")
    assert s.down("ops/flow") == 60


def test_a_broken_replica_uses_up_the_budget_for_the_healthy_ones():
    objects = [node("a"), node("b"), node("c"), pod("db", 0, "a", kind="StatefulSet"), pod("db", 1, "b", kind="StatefulSet"),
               pod("db", 2, "c", kind="StatefulSet", ready=False), budget("db", maxUnavailable=1)]
    assert sim(objects).step("a").state == "blocked"
    assert sim(objects).step("c").state == "patched"  # an unready pod may go while the healthy ones meet the budget
    fixed = sim(objects)
    fixed.apply([{"op": "repair", "pod": "ops/db-2"}])
    assert fixed.step("a").state == "patched"


def test_unready_pod_and_eviction_policy():
    # One of two is healthy, two are needed: IfHealthyBudget refuses even the unready pod, AlwaysAllow lets it go.
    pods = [*AB, pod("db", 0, "a", ready=False), pod("db", 1, "b")]
    assert sim([*pods, budget("db", minAvailable=2)]).step("a").state == "blocked"
    assert sim([*pods, budget("db", minAvailable=2, unhealthyPodEvictionPolicy="AlwaysAllow")]).step("a").state == "patched"


def test_kubectl_refuses_a_bare_pod_before_it_evicts_anything():
    s = sim([*AB, *app("api", ["a"]), pod("shell", 0, "a", kind=None)])
    step = s.step("a")
    assert step.state == "refused" and step.settled == 0 and s.down("ops/api") == 0
    assert step.problems[0]["kind"] == "bare_pod"


def test_etcd_quorum():
    three = [node(n) for n in ("m1", "m2", "m3")]
    assert sim([*three, *[etcd(n) for n in ("m1", "m2", "m3")]]).step("m1").state == "patched"
    s = sim([*three, etcd("m1"), etcd("m2", ready=False), etcd("m3")])
    assert s.step("m1").problems[0]["kind"] == "quorum"
    assert s.step("m2").state == "patched"  # the sick member can go: two healthy ones stay
    lone = sim([node("m1"), etcd("m1")])
    assert lone.step("m1").state == "patched"


def test_lost_node_keeps_its_volume_and_uses_the_budget():
    objects = [node("a"), node("b"), node("c")]
    for i, n in enumerate("abc"):
        objects += [pod("db", i, n, kind="StatefulSet", claim=f"d{i}"), *local_volume(f"d{i}", n)]
    objects.append(budget("db", maxUnavailable=1))
    s = sim(objects)
    s.step("a", lost_at=1800)
    assert s.t == 1800 and not s.nodes["a"].ready
    assert s.clone().step("b").state == "blocked"
    s.returned("a", 2400)
    assert s.t == 2460  # db-0 starts at 2400 and is Ready 60 s later
    assert s.step("b").state == "patched"


def test_new_budget_follows_the_controller_not_the_rack_a_pod_was_on():
    # Newer Kubernetes copies the node's zone label onto the pod. A budget that selected it would never see
    # the replacement in the other rack, and the second eviction would wait for ever.
    objects = [node("a", labels={"topology.kubernetes.io/zone": "r1"}), node("b", labels={"topology.kubernetes.io/zone": "r2"}),
               *app("tiles", ["a", "a"])]
    for p in objects[2:]:
        p["metadata"]["labels"]["topology.kubernetes.io/zone"] = "r1"
    s = sim(objects)
    s.apply([{"op": "new_budget", "id": "ops/tiles", "min_available": 1}])
    assert s.budgets["ops/tiles-window"]["selector"] == {"matchLabels": {"app": "tiles"}}
    assert s.step("a").problems == []
    assert {p.labels["topology.kubernetes.io/zone"] for p in s.pods.values()} == {"r2"}


def test_pod_that_stops_slower_than_the_timeout_fails_the_drain():
    # 15 min to shut down, 10 min drain timeout: kubectl gives up at 600 with the pod still terminating.
    s = sim([*AB, *app("db", ["a"], kind="StatefulSet", grace=900)])
    step = s.step("a")
    assert step.state == "blocked" and step.back is None
    assert step.problems[0] == {"kind": "slow_stop", "object": "ops/db-0", "seconds": 900, "pods": ["ops/db-0"]}
    assert step.settled == 960  # gone at 900, replacement Ready 60 s later


def test_clone_does_not_share_state():
    s = sim([*AB, *app("api", ["a"])])
    s.clone().step("a")
    assert s.t == 0 and s.down("ops/api") == 0 and next(iter(s.pods.values())).node == "a"


@pytest.mark.parametrize("variant", range(6))
def test_required_anti_affinity_keeps_copies_apart(variant):
    apart = {"affinity": {"podAntiAffinity": {"requiredDuringSchedulingIgnoredDuringExecution": [
        {"labelSelector": {"matchLabels": {"app": "fe"}}, "topologyKey": "kubernetes.io/hostname"}]}}}
    s = Sim(Site([node("a"), node("b"), node("c"), *app("fe", ["a", "b"], **apart)]), Settings(patch_min=10), variant)
    assert s.step("a").problems == []
    assert sorted(p.node for p in s.pods.values()) == ["b", "c"]

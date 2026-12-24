"""Each rule against a case small enough to work out on paper."""

import json

import pytest
from helpers import breaks, chg, deployment, docs, node, pdb, plan, rc, upgrade, ws

from windowdesk.world import World

ONE_NODE = node("n1")


@pytest.mark.parametrize("replicas, spec, blocked", [
    (2, "minAvailable: 2", True),      # 2 healthy, 2 must stay: 0 may go
    (3, "minAvailable: 2", False),     # 1 may go
    (2, "minAvailable: 51%", True),    # 1.02 rounds up to 2
    (2, "minAvailable: 50%", False),   # 1 must stay
    (4, "maxUnavailable: 0", True),
    (4, "maxUnavailable: 10%", False),  # 0.4 rounds up to 1
    (1, "minAvailable: 1", True),
])
def test_node_upgrade_needs_a_budget_that_lets_a_pod_go(replicas, spec, blocked):
    live = docs(ONE_NODE, deployment("web", replicas), pdb("web", spec))
    assert breaks(ws(live, chg("up", upgrade())), [], "up") == (["drain"] if blocked else [])


def test_control_plane_only_upgrade_drains_nothing():
    live = docs(ONE_NODE, deployment("web", 1), pdb("web", "minAvailable: 1"))
    assert breaks(ws(live, chg("up", upgrade(pool=False))), [], "up") == []


def test_budget_on_pods_pinned_to_another_pool_does_not_block():
    pinned = deployment("web", 1, extra="      nodeSelector: {agentpool: gpu}\n")
    live = docs(ONE_NODE, node("n2", "gpu"), pinned, pdb("web", "minAvailable: 1"))
    assert breaks(ws(live, chg("up", upgrade())), [], "up") == []


def test_autoscaler_floor_counts_as_the_replica_number():
    hpa = """apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata: {name: web}
spec: {minReplicas: 2, maxReplicas: 9, scaleTargetRef: {kind: Deployment, name: web}}
"""
    live = docs(ONE_NODE, deployment("web", 9), hpa, pdb("web", "minAvailable: 2"))
    assert breaks(ws(live, chg("up", upgrade())), [], "up") == ["drain"]


def test_removed_api_fails_only_once_the_cluster_has_moved_on():
    space = ws(ONE_NODE, chg("up", upgrade("1.24", "1.25")), chg("app", pdb("web", "minAvailable: 1", "policy/v1beta1")),
               version="1.24")
    assert breaks(space, [], "app") == []
    assert breaks(space, ["up"], "app") == ["api"]


def test_api_that_is_not_served_yet_fails_until_the_upgrade():
    hpa = "apiVersion: autoscaling/v2\nkind: HorizontalPodAutoscaler\nmetadata: {name: web}\nspec: {}\n"
    space = ws(ONE_NODE, chg("up", upgrade("1.22", "1.23")), chg("app", hpa), version="1.22")
    assert breaks(space, [], "app") == ["api"]
    assert breaks(space, ["up"], "app") == []


def test_control_plane_moves_one_minor_at_a_time_and_nodes_never_lead():
    assert breaks(ws(ONE_NODE, chg("up", upgrade("1.31", "1.33"))), [], "up") == ["version"]
    pool = {"name": "apps", "kubernetes_cluster_id": "/x/managedClusters/k", "node_count": 1}
    ahead = plan(rc("azurerm_kubernetes_cluster_node_pool.apps", {**pool, "orchestrator_version": "1.31"},
                    {**pool, "orchestrator_version": "1.32"}))
    assert breaks(ws(ONE_NODE, chg("up", ahead)), [], "up") == ["version"]


def test_deleting_what_a_running_workload_reads():
    url = "https://sqs.us-east-1.amazonaws.com/111122223333/old-events"
    gone = plan(rc("aws_sqs_queue.old", {"name": "old-events", "url": url}, None, ("delete",)))
    space = ws(docs(ONE_NODE, deployment("web", env=url)), chg("drop", gone), chg("app", deployment("web", env="new-events")))
    assert breaks(space, [], "drop") == ["missing"]
    assert breaks(space, ["app"], "drop") == ["lock"]  # safe for the app, but its old version could not come back
    assert World(space).effects[0].one_way


def test_a_name_inside_a_longer_name_is_not_a_reference():
    gone = plan(rc("aws_sqs_queue.old", {"name": "old-events"}, None, ("delete",)))
    space = ws(docs(ONE_NODE, deployment("web", env="old-events-archive")), chg("drop", gone))
    assert breaks(space, [], "drop") == []


def test_replaced_address_that_is_only_known_after_apply_is_gone():
    moved = plan(rc("azurerm_public_ip.out", {"name": "egress-ip", "ip_address": "203.0.113.10"}, {"name": "egress-ip"},
                    ("delete", "create"), {"ip_address": True}))
    assert breaks(ws(docs(ONE_NODE, deployment("web", env="203.0.113.10")), chg("ip", moved)), [], "ip") == ["missing"]
    assert breaks(ws(docs(ONE_NODE, deployment("web", env="egress-ip")), chg("ip", moved)), [], "ip") == []


def test_release_waits_for_the_resource_another_team_creates():
    made = plan(rc("aws_sqs_queue.new", None, {"name": "new-events"}, ("create",)))
    space = ws(docs(ONE_NODE, deployment("web")), chg("app", deployment("web", env="new-events")), chg("tf", made))
    assert breaks(space, [], "app") == ["missing"]
    assert breaks(space, ["tf"], "app") == []


@pytest.mark.parametrize("sql, column, applied, expect", [
    ("ALTER TABLE public.pay DROP COLUMN IF EXISTS ref, DROP CONSTRAINT c;", "pay.ref", [], ["missing"]),
    ("alter table pay rename column ref to ref2;", "pay.ref", [], ["missing"]),
    ("DROP TABLE pay;", "pay.ref", [], ["missing"]),
    ("-- DROP TABLE pay;\nALTER TABLE pay ALTER ref SET DEFAULT 'DROP TABLE pay;';", "pay.ref", [], []),
    ("ALTER TABLE other DROP COLUMN ref;", "pay.ref", [], []),
])
def test_migration_against_the_columns_a_workload_declares(sql, column, applied, expect):
    space = ws(docs(ONE_NODE, deployment("web", columns=column)), chg("db", sql))
    assert breaks(space, applied, "db") == expect


def test_release_that_reads_a_column_runs_after_the_migration_that_adds_it():
    space = ws(docs(ONE_NODE, deployment("web")), chg("app", deployment("web", columns="pay.token")),
               chg("db", "ALTER TABLE pay ADD COLUMN token text;"))
    assert breaks(space, [], "app") == ["missing"]
    assert breaks(space, ["db"], "app") == []


def test_two_changes_that_fit_alone_but_not_together():
    # 2 nodes x 4 cpu = 8. Live 3 x 1 = 3. Growing to 5 fits 8; one node fits 3; 5 on one node does not.
    pool = {"name": "apps", "kubernetes_cluster_id": "/x/managedClusters/k"}
    shrink = plan(rc("azurerm_kubernetes_cluster_node_pool.apps", {**pool, "node_count": 2}, {**pool, "node_count": 1}))
    space = ws(docs(ONE_NODE, node("n2"), deployment("web", 3, "1")), chg("shrink", shrink), chg("grow", deployment("web", 5, "1")))
    assert breaks(space, [], "shrink") == breaks(space, [], "grow") == []
    assert breaks(space, ["shrink"], "grow") == breaks(space, ["grow"], "shrink") == ["capacity"]


def test_two_pipelines_writing_one_object():
    space = ws(ONE_NODE, chg("a", deployment("web", image="2")), chg("b", deployment("web", image="3")),
               chg("c", deployment("web", image="2")))
    assert breaks(space, ["a"], "b") == ["collision"]
    assert breaks(space, ["a"], "c") == []


def test_second_saved_plan_on_one_state_is_stale():
    a = plan(rc("azurerm_log.a", {"days": 1}, {"days": 2}))
    b = plan(rc("azurerm_log.b", {"days": 1}, {"days": 2}))
    space = ws(ONE_NODE, chg("a", a, state="s"), chg("b", b, state="s"), chg("c", b, state="t"))
    world = World(space)
    assert [f.rule for f in world.check(1, 1)] == ["stale"]
    assert world.minutes(1, 1) == 20 and world.minutes(0, 1) == 10
    assert world.check(1, 2) == []


def test_changeset_delete_is_read_and_conditional_replacement_is_flagged():
    change_set = json.dumps({"Changes": [
        {"Type": "Resource", "ResourceChange": {"Action": "Remove", "LogicalResourceId": "Q", "ResourceType": "AWS::SQS::Queue",
                                                "PhysicalResourceId": "https://sqs/1/old-events"}},
        {"Type": "Resource", "ResourceChange": {"Action": "Modify", "LogicalResourceId": "D", "ResourceType": "AWS::RDS::DBInstance",
                                                "PhysicalResourceId": "orders-db", "Replacement": "Conditional"}}]})
    space = ws(docs(ONE_NODE, deployment("web", env="old-events")), chg("cf", change_set))
    found = World(space).check(0, 0)
    assert [(f.rule, f.level) for f in found] == [("missing", "break"), ("note", "warn")]


@pytest.mark.parametrize("text", [
    "", "{", "{}", '{"resource_changes": 3}', '{"resource_changes": [{"change": {"actions": "x"}}]}', "[1,2]",
    "apiVersion: v1\nkind: [", "apiVersion: apps/v1\nkind: Deployment\nmetadata: {name: a}\nspec: {replicas: many}",
    "apiVersion: v1\nkind: ConfigMap\nmetadata: &a {name: x}\ndata: *a", "hello world", "[" * 5000,
    '{"resource_changes": [], "errored": true}',
])
def test_what_cannot_be_read_is_held_and_never_waved_through(text):
    assert breaks(ws(ONE_NODE, chg("x", text)), [], "x") == ["unreadable"]

"""Schedules small enough to work out on paper."""

from helpers import BASE_SETTINGS, PROVIDERS, deployment

from promisedesk.schedule import Step, run
from promisedesk.verdict import check


def times(steps, people):
    return {s.key: (s.start, s.end) for s in run(steps, people)}


def test_one_person_starts_the_long_wait_first_and_works_while_it_runs():
    steps = [
        Step("short", "", hands=10, wait=0, needs=(), rank=0),
        Step("restore", "", hands=10, wait=100, needs=(), rank=0),
        Step("after", "", hands=30, wait=0, needs=("restore",), rank=0),
    ]
    assert times(steps, 1) == {"restore": (0, 110), "short": (10, 20), "after": (110, 140)}


def test_a_second_person_only_helps_where_hands_are_the_limit():
    steps = [Step(k, "", hands=60, wait=0, needs=(), rank=0) for k in ("a", "b", "c", "d")]
    assert max(end for _, end in times(steps, 1).values()) == 240
    assert max(end for _, end in times(steps, 2).values()) == 120
    wait = [Step("copy", "", hands=10, wait=300, needs=(), rank=0)]
    assert times(wait, 1) == times(wait, 5)


def test_the_tighter_promise_goes_first_when_hands_are_short():
    steps = [Step("later", "", 60, 0, (), rank=1), Step("first", "", 30, 0, (), rank=0)]
    assert times(steps, 1) == {"first": (0, 30), "later": (30, 90)}


def test_nobody_stands_idle_while_a_less_urgent_step_is_ready():
    steps = [
        Step("wait", "", hands=0, wait=50, needs=(), rank=0),
        Step("urgent", "", hands=20, wait=0, needs=("wait",), rank=0),
        Step("other", "", hands=30, wait=0, needs=(), rank=5),
    ]
    assert times(steps, 1) == {"wait": (0, 50), "other": (0, 30), "urgent": (50, 70)}


STATELESS = """
resource "aws_eks_cluster" "main" {
  name = "main"
}
"""
RECOVERY_CLUSTER = """
resource "aws_vpc" "recovery" {
  provider = aws.recovery
}
resource "aws_eks_cluster" "recovery" {
  provider = aws.recovery
  name     = "recovery"
}
resource "aws_eks_node_group" "recovery" {
  provider     = aws.recovery
  cluster_name = "recovery"
}
"""
MEASURED = """
measured:
  decide_to_fail_over: 30m
  rebuild_terraform_state: 120m
  build_network: 20m
  build_cluster: 60m
  scale_up_cluster: 15m
  deploy_service: 10m
  promote_replica: 20m
"""


def result(tf, extra=MEASURED, manifests=None):
    return check(PROVIDERS + tf, manifests or deployment(), BASE_SETTINGS + extra)


def test_no_cluster_and_no_state_adds_up_by_hand():
    # 30 decide + 120 rebuild state + 20 network + 60 cluster + 10 deploy
    promise = result(STATELESS).promises[0]
    assert (promise.minutes, promise.verdict) == (240, "kept")
    slower = MEASURED.replace("build_cluster: 60m", "build_cluster: 61m")
    assert result(STATELESS, slower).promises[0].verdict == "late"


def test_a_waiting_cluster_takes_the_state_out_of_the_way():
    # 30 decide + 15 more nodes + 10 deploy
    found = result(STATELESS + RECOVERY_CLUSTER)
    assert found.promises[0].minutes == 55
    assert not any(s.key == "state" for s in found.steps)


def test_a_cluster_without_nodes_counts_as_not_built():
    bare = RECOVERY_CLUSTER.split('resource "aws_eks_node_group"')[0]
    assert any(s.key == "state" for s in result(STATELESS + bare).steps)


DATABASE = """
resource "aws_db_instance" "main" {
  identifier              = "main-db"
  backup_retention_period = 7
}
"""


def test_lost_data_beats_a_fast_cluster():
    found = result(DATABASE + RECOVERY_CLUSTER, manifests=deployment(env={"DB_HOST": "main-db.data.internal"}))
    assert (found.promises[0].verdict, found.promises[0].minutes) == ("never", None)


def test_a_promise_takes_the_worst_of_every_service_it_calls():
    manifests = "---".join(
        [
            deployment("app", env={"LEDGER_URL": "http://ledger.prod.svc"}),
            deployment("ledger", env={"DB_HOST": "main-db.data.internal", "APP_URL": "http://app"}),
            "\napiVersion: v1\nkind: Service\nmetadata: {name: ledger, namespace: prod}\nspec: {selector: {app: ledger}}\n",
            "\napiVersion: v1\nkind: Service\nmetadata: {name: app, namespace: prod}\nspec: {selector: {app: app}}\n",
        ]
    )
    found = result(DATABASE + RECOVERY_CLUSTER, manifests=manifests)
    assert found.promises[0].verdict == "never"
    assert found.promises[0].stores == ["main-db"]


def test_an_unknown_store_is_never_reported_as_kept():
    found = result(STATELESS + RECOVERY_CLUSTER, manifests=deployment(env={"DB_HOST": "somewhere.internal"}))
    assert found.promises[0].verdict == "unknown"


def test_data_older_than_promised_is_its_own_verdict():
    replica = """
resource "aws_db_instance" "copy" {
  provider            = aws.recovery
  replicate_source_db = aws_db_instance.main.arn
}
"""
    env = deployment(env={"DB_HOST": "main-db.data.internal"})
    lag = MEASURED + "  replica_lag: {}m\n"
    for minutes, verdict in ((15, "kept"), (16, "stale")):
        found = result(DATABASE + RECOVERY_CLUSTER + replica, lag.format(minutes), env)
        assert (found.promises[0].verdict, found.promises[0].loss) == (verdict, minutes)


def test_a_time_nobody_measured_is_marked():
    promise = result(STATELESS + RECOVERY_CLUSTER, MEASURED.replace("  deploy_service: 10m\n", "")).promises[0]
    assert promise.estimates == ["Start app"]
    assert result(STATELESS + RECOVERY_CLUSTER).promises[0].estimates == []


def test_dns_cannot_be_changed_when_its_control_region_is_the_one_that_is_gone():
    tf = (PROVIDERS + STATELESS + RECOVERY_CLUSTER).replace("us-west-2", "us-east-1")
    ingress = """---
apiVersion: v1
kind: Service
metadata: {name: app, namespace: prod}
spec: {selector: {app: app}}
---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata: {name: edge, namespace: prod}
spec:
  rules:
    - host: app.example
      http: {paths: [{backend: {service: {name: app}}}]}
"""
    settings = BASE_SETTINGS.replace("us-west-2", "us-east-1")
    assert check(tf, deployment() + ingress, settings).promises[0].verdict == "unknown"
    assert check(tf, deployment(), settings).promises[0].verdict == "kept"

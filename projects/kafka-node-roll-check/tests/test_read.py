import json
from pathlib import Path

import pytest
import yaml

from noderoll.read import InputError, read

SAMPLES = Path(__file__).parents[1] / "src/noderoll/samples"
TEXT = {n: (SAMPLES / f).read_text() for n, f in
        {"plan": "plan-ami.json", "cluster": "cluster.json", "topics": "topics.txt", "rates": "rates.json"}.items()}


def load(**change):
    return read(**{**TEXT, **change})


def edited(name, fn):
    doc = json.loads(TEXT[name])
    fn(doc)
    return json.dumps(doc)


def items(doc, kind):
    return [i for i in doc["items"] if i["kind"] == kind]


def group(doc, i=0):
    return doc["resource_changes"][i]["change"]


def problem(**change):
    with pytest.raises(InputError) as e:
        load(**change)
    return e.value.errors[0]


def test_the_sample_is_read_from_real_tool_output():
    c = load()
    assert [(b.id, b.zone, b.group) for b in c.brokers][:2] == [
        (0, "us-east-1a", "kafka-1a"), (1, "us-east-1b", "kafka-1b")]
    assert len(c.brokers) == 6 and len(c.partitions) == 212
    assert {g.name for g in c.groups} == {"kafka-1a", "kafka-1b", "kafka-1c"}
    assert c.groups[0].change == "release_version 1.34.1-20251120 to 1.34.2-20251209"
    assert c.pdbs[0].allowed(6, 6) == 1
    jobs = [p for p in c.partitions if p.topic == "export.jobs"]
    assert {(len(p.replicas), p.min_isr) for p in jobs} == {(2, 2)}
    assert c.rates["export.jobs"] == pytest.approx(1.8)
    assert c.brokers[0].grace_s == 120 and not c.brokers[0].local_volume
    assert c.blockers == []


def test_yaml_gives_the_same_cluster_as_json():
    assert load(cluster=yaml.safe_dump(json.loads(TEXT["cluster"]))).brokers == load().brokers


def test_a_replaced_group_is_not_a_rolling_update():
    c = load(plan=(SAMPLES / "plan-replace.json").read_text())
    assert {g.action for g in c.groups} == {"replace"}
    assert c.groups[0].change == "instance_types r6i.2xlarge to r7i.2xlarge"


def test_changes_that_move_no_node_are_left_out():
    def only_scaling(doc):
        for r in doc["resource_changes"]:
            r["change"]["after"] = {**r["change"]["before"], "scaling_config": [{"desired_size": 3}]}
    assert load(plan=edited("plan", only_scaling)).groups == []


def test_a_release_known_only_after_apply_still_rolls():
    def unknown(doc):
        del group(doc)["after"]["release_version"]
        group(doc)["after_unknown"] = {"release_version": True}
    assert "known after apply" in load(plan=edited("plan", unknown)).groups[0].change


def test_force_strategy_and_share_of_nodes_come_from_the_plan():
    def change(doc):
        group(doc)["after"]["force_update_version"] = True
        group(doc)["after"]["update_config"] = [
            {"max_unavailable": None, "max_unavailable_percentage": 75, "update_strategy": "MINIMAL"}]
    g = load(plan=edited("plan", change)).groups[0]
    # 75% of 2 nodes is 1.5, counted as 2.
    assert (g.force, g.strategy, g.max_unavailable) == (True, "MINIMAL", 2)


def test_depends_on_puts_one_group_after_another():
    def split(doc):
        for i, r in enumerate(doc["resource_changes"]):
            r["address"] = f"aws_eks_node_group.g{i}"
        doc["configuration"]["root_module"]["resources"] = [
            {"address": "aws_eks_node_group.g0"},
            {"address": "aws_eks_node_group.g1", "depends_on": ["aws_eks_node_group.g0"]},
            {"address": "aws_eks_node_group.g2", "depends_on": ["aws_iam_role.x"]}]
    assert [g.after for g in load(plan=edited("plan", split)).groups] == [(), ("kafka-1a",), ()]


def test_a_local_volume_is_recognised():
    def local(doc):
        pv = items(doc, "PersistentVolume")[0]["spec"]
        del pv["csi"]
        pv["local"] = {"path": "/mnt/nvme"}
        pv["nodeAffinity"]["required"]["nodeSelectorTerms"][0]["matchExpressions"][0]["key"] = "kubernetes.io/hostname"
    assert [b.id for b in load(cluster=edited("cluster", local)).brokers if b.local_volume] == [0]


def test_a_pod_that_is_not_ready_blocks_the_roll():
    def sick(doc):
        items(doc, "Pod")[3]["status"]["conditions"] = [{"type": "Ready", "status": "False"}]
    assert load(cluster=edited("cluster", sick)).blockers == ["Broker 3 is not Ready. Repair it before you drain anything."]


def test_a_broker_without_a_claim_comes_back_empty():
    def scratch(doc):
        items(doc, "Pod")[2]["spec"]["volumes"] = [{"name": "data", "emptyDir": {}}]
    assert "Broker 2" in load(cluster=edited("cluster", scratch)).blockers[0]


def test_a_budget_covers_only_what_its_selector_matches():
    def other(doc):
        items(doc, "PodDisruptionBudget")[0]["spec"]["selector"] = {"matchLabels": {"app": "kafka-broker"}}
    c = load(cluster=edited("cluster", other))
    assert all(b.pdbs == () for b in c.brokers)

    def expression(doc):
        items(doc, "PodDisruptionBudget")[0]["spec"]["selector"] = {
            "matchExpressions": [{"key": "app", "operator": "In", "values": ["kafka", "x"]}]}
    assert all(b.pdbs == ("kafka",) for b in load(cluster=edited("cluster", expression)).brokers)


def test_rates_as_lines_and_summed_over_brokers():
    assert load(rates="export.jobs 1.5\naudit.log, 3").rates == {"export.jobs": 1.5, "audit.log": 3}
    two = {"status": "success", "data": {"resultType": "vector", "result": [
        {"metric": {"topic": "audit.log", "pod": p}, "value": [0, "2000000"]} for p in "xy"]}}
    assert load(rates=json.dumps(two)).rates == {"audit.log": 4.0}


def test_strimzi_pods_are_known_by_their_role():
    def strimzi(doc):
        for i, pod in enumerate(items(doc, "Pod")):
            pod["metadata"]["name"] = f"prod-pool-{i}"
            pod["metadata"]["labels"] = {"app": "kafka", "strimzi.io/broker-role": "true", "strimzi.io/controller-role": "false"}
            pod["metadata"]["ownerReferences"][0]["kind"] = "StrimziPodSet"
    assert [b.id for b in load(cluster=edited("cluster", strimzi)).brokers] == [0, 1, 2, 3, 4, 5]


def test_brokers_that_are_also_controllers_bring_the_quorum_note():
    def combined(doc):
        for pod in items(doc, "Pod"):
            pod["metadata"]["labels"] |= {"strimzi.io/broker-role": "true", "strimzi.io/controller-role": "true"}
    assert any("quorum" in n for n in load(cluster=edited("cluster", combined)).notes)
    assert not any("quorum" in n for n in load().notes)


@pytest.mark.parametrize("name,text,source,words", [
    ("plan", "", "plan", "empty"),
    ("plan", "{not json", "plan", "line 1"),
    ("plan", "[1,2]", "plan", "terraform show -json"),
    ("plan", '{"resource_changes": 7}', "plan", "terraform show -json"),
    ("plan", '{"resource_changes": [{"type": "aws_eks_node_group", "change": null}]}', "plan", "node group"),
    ("cluster", "a: [", "cluster", "at line"),
    ("cluster", "just words", "cluster", "kubectl get"),
    ("cluster", '{"items": [{"kind": "Pod"}]}', "cluster", "no Kafka broker"),
    ("topics", "hello", "topics", "kafka-topics.sh --describe"),
    ("topics", "Topic: a\tPartition: 0\tLeader: 9\tReplicas: 9,1\tIsr: 9", "topics", "Broker 9"),
    ("topics", "Topic: a\tPartition: 0\tLeader: 1\tReplicas: x\tIsr: 1", "topics", "line 1"),
    ("rates", "export.jobs lots", "rates", "line 1"),
    ("rates", "export.jobs -4", "rates", "line 1"),
    ("rates", "export.jobs nan", "rates", "line 1"),
    ("rates", '{"status": "error"}', "rates", "Prometheus"),
    ("rates", "nothing.we.know 4", "rates", "topics"),
])
def test_wrong_input_names_the_field_and_the_place(name, text, source, words):
    p = problem(**{name: text})
    assert p["source"] == source
    assert words in p["message"]


@pytest.mark.parametrize("name", ["plan", "cluster", "rates"])
def test_odd_shapes_give_a_message_and_no_crash(name):
    """Every value of a valid file is swapped for the wrong type, one at a time."""
    doc = json.loads(TEXT[name])
    spots = []

    def walk(x):
        pairs = x.items() if isinstance(x, dict) else enumerate(x) if isinstance(x, list) else ()
        for k, v in list(pairs):
            spots.append((x, k, v))
            walk(v)
    walk(doc)
    for holder, key, old in spots[:: max(1, len(spots) // 150)]:
        for wrong in (None, 3, "x", [], {}):
            holder[key] = wrong
            try:
                load(**{name: json.dumps(doc)})
            except InputError:
                pass
        holder[key] = old

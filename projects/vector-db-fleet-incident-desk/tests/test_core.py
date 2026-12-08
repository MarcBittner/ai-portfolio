import pytest

from fleetdesk import llm
from fleetdesk.actions import check, dry_run
from fleetdesk.analyze import (
    blast,
    classify,
    closure,
    correlate,
    correlate_changes,
    frontier,
    mine_templates,
    root_of,
    slo,
)
from fleetdesk.evaluate import check as gate
from fleetdesk.evaluate import load_baseline, run
from fleetdesk.redact import redact
from fleetdesk.scenarios import BY_ID, CLUSTER, FLEET


def incidents(sid):
    return correlate(BY_ID[sid])["incidents"]


def test_redaction_removes_secrets_and_counts():
    text, c = redact("owner ops@example.com token=abc123 jwt eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.c2ln")
    assert "ops@example.com" not in text and "abc123" not in text and "eyJ" not in text
    assert c == {"jwt": 1, "secret_kv": 1, "email": 1}


def test_regional_throttle_collapses_five_clusters_into_one_incident():
    inc = incidents("storm-1")
    os_ = [i for i in inc if i["cause"] == "objectstore_throttle"]
    assert len(os_) == 1 and len(os_[0]["clusters"]) == 5 and os_[0]["naive_groups"] == 5
    assert os_[0]["frontier"] == ["datanode", "indexnode", "querynode"]


def test_flapping_warnings_are_suppressed_and_real_alerts_are_not():
    assert all(i["suppressed"] for i in incidents("storm-6"))
    s1 = incidents("storm-1")
    assert sorted(i["suppressed"] for i in s1) == [False, False, True, True]


def test_same_region_different_causes_and_far_apart_in_time_do_not_merge():
    s5 = incidents("storm-5")
    assert sorted(i["cause"] for i in s5) == ["objectstore_throttle", "objectstore_throttle", "querynode_oom"]
    s2 = incidents("storm-2")
    assert sorted(i["cause"] for i in s2) == ["bad_rollout", "mq_backlog"]


def test_two_releases_in_one_cloud_stay_separate():
    rolls = [i for i in incidents("storm-8") if i["cause"] == "bad_rollout"]
    assert sorted(len(i["clusters"]) for i in rolls) == [1, 2]
    assert {i["release"] for i in rolls} == {"milvus-2.5.1", "milvus-2.4.10"}


def test_conflicting_signatures_abstain():
    cause, score = classify(["503 SlowDown Please reduce your request rate", "etcdserver: request timed out"])
    assert cause == "undetermined" and score == {"objectstore_throttle": 1, "etcd_space": 1}
    assert classify(["compaction finished"]) == ("undetermined", {})
    tie = [i for i in incidents("storm-7") if not i["suppressed"] and i["cause"] == "undetermined"]
    assert len(tie) == 1 and root_of("undetermined", tie[0]["frontier"])["root"] is None


def test_dependency_closure_and_frontier():
    assert closure("proxy") >= {"querynode", "datanode", "objectstore", "etcd", "mq"}
    st = BY_ID["storm-1"]
    etcd = next(i for i in incidents("storm-1") if i["cause"] == "etcd_space")
    assert etcd["frontier"] == ["etcd"]
    assert frontier([a for a in st.alerts if a.cluster == "gke-usc1-b"]) == ["etcd"]


def test_root_must_be_reachable_from_frontier():
    assert root_of("objectstore_throttle", ["datanode", "indexnode"])["consistent"]
    assert not root_of("etcd_space", ["querynode"])["note"].startswith("etcd is itself")
    assert root_of("mq_backlog", ["mq"])["note"] == "mq is itself firing"


def test_change_correlation_needs_window_scope_and_kind():
    st = BY_ID["storm-4"]
    inc = next(i for i in incidents("storm-4") if i["cause"] == "indexnode_starved")
    r = correlate_changes(st, inc["cause"], inc["clusters"], inc["t0"])
    assert len(r["culprits"]) == 1
    assert correlate_changes(st, inc["cause"], inc["clusters"], inc["t0"] + 200)["culprits"] == []
    assert correlate_changes(st, inc["cause"], ["aks-weu-a"], inc["t0"])["culprits"] == []
    assert correlate_changes(st, "etcd_space", inc["clusters"], inc["t0"])["culprits"] == []


def test_rollout_blames_every_cluster_change_but_not_decoys():
    st = BY_ID["storm-2"]
    inc = next(i for i in incidents("storm-2") if i["cause"] == "bad_rollout")
    r = correlate_changes(st, inc["cause"], inc["clusters"], inc["t0"])
    assert len(r["culprits"]) == 4
    assert all("helm upgrade" in c["text"] for c in r["candidates"] if c["implicated"])


def test_template_mining_masks_variable_tokens():
    logs = [{"cluster": "a", "text": f"flush segment seg-{n} failed: 503 SlowDown attempt {n % 5}/5"} for n in range(1000, 1012)]
    logs.append({"cluster": "b", "text": "compaction finished: 4 segments merged in 120ms"})
    t = mine_templates(logs)
    assert len(t) == 2 and t[0]["count"] == 12 and t[0]["novel"] and not t[1]["novel"]
    assert "<*>" in t[0]["template"] and "seg-" not in t[0]["template"]


def test_blast_and_slo_use_tenant_weights():
    b = blast(["eks-use1-a", "eks-use1-b"])
    assert b["tenants"] == CLUSTER["eks-use1-a"].tenants + CLUSTER["eks-use1-b"].tenants
    assert b["fleet_tenants"] == sum(c.tenants for c in FLEET)
    st = BY_ID["storm-1"]
    page = slo(["gke-usc1-b"], st.err, 12)
    quiet = slo(["aks-eus2-a"], st.err, 10)
    assert page["severity"] == "page" and quiet["severity"] == "none"


def test_gate_blocks_destructive_and_allows_runbook_verbs():
    assert check("kubectl --context eks-use1-a -n milvus get pods")[0]
    assert check("helm --kube-context eks-euw1-a -n milvus rollback milvus")[0]
    for bad in ("kubectl delete namespace milvus", "kubectl -n milvus scale deploy/x --replicas=0", "etcdctl del --prefix /",
                "kubectl get pods; rm -rf /", "helm uninstall milvus"):
        assert not check(bad)[0], bad


def test_second_approver_for_defrag_scale_and_apply():
    for cmd in ("etcdctl --endpoints=milvus-etcd.milvus:2379 defrag",
                "kubectl --context c -n milvus scale deploy/milvus-querynode --replicas=6",
                "terraform apply -var node_pool.max_size=previous"):
        assert dry_run(cmd, "")["status"] == "needs_second_approver"
        assert dry_run(cmd, "dana")["status"] == "dry_run_ok"
    assert dry_run("kubectl --context c -n milvus get pods", "")["status"] == "dry_run_ok"


def test_llm_verify_checks_ids_commands_and_cluster_scope():
    ok = llm.verify("ROOT CAUSE: throttled [a1] [t1]\nCMD: kubectl --context eks-use1-a -n milvus get pods", {"a1", "t1"}, {"eks-use1-a"})
    assert ok["valid"] and ok["commands"][0]["allowed"]
    bad = llm.verify("It was DNS [a99].\nCMD: kubectl delete ns milvus", {"a1"}, {"x"})
    assert not bad["valid"] and not bad["commands"][0]["allowed"]
    other = llm.verify("x [a1]\nCMD: kubectl --context gke-other -n milvus get pods", {"a1"}, {"eks-use1-a"})
    assert not other["commands"][0]["allowed"]
    assert not llm.verify("no cites", {"a1"}, set())["valid"]


def test_eval_matches_baseline_and_gate_trips_on_regression():
    res = run()
    assert gate(res, load_baseline()) == []
    worse = {**res, "overall": {**res["overall"], "pair_recall": res["overall"]["pair_recall"] - 0.2}}
    assert gate(worse, load_baseline())
    assert res["overall"]["noise_suppressed"] == "7/7" and res["overall"]["real_alerts_wrongly_suppressed"] == 0


@pytest.mark.parametrize("sid", sorted(BY_ID))
def test_every_alert_lands_in_exactly_one_incident(sid):
    st = BY_ID[sid]
    seen = [a for i in incidents(sid) for a in i["alerts"]]
    assert sorted(seen) == sorted(a.id for a in st.alerts)

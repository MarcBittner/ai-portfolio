from fastapi.testclient import TestClient

from pcephops import data
from pcephops.api import app

c = TestClient(app)


def cluster(cid):
    return next(x for x in c.get("/api/ceph").json() if x["id"] == cid)


def test_health_and_page():
    assert c.get("/health").json()["ok"] is True
    assert "Proxmox" in c.get("/").text


def test_hetzner_cluster_is_healthy_today_but_cannot_lose_a_node():
    f = cluster("fsn-prod")
    assert f["used_pct"] < data.NEARFULL * 100
    assert f["survives_node_loss"] is False
    assert f["after_node_loss_pct"] > data.NEARFULL * 100
    assert f["tb_short_after_loss"] > 0
    assert f["upgrade"]["ok"] is False and "Blocked" in f["upgrade"]["text"]


def test_ovh_cluster_can_upgrade_and_headroom_is_node_loss_adjusted():
    r = cluster("rbx-prod")
    assert r["upgrade"]["ok"] is True
    assert 0 < r["days_to_nearfull_after_loss"] < r["days_to_nearfull"]


def test_estate_covers_owned_sites_and_clouds_and_reconciles_with_the_bills():
    e = c.get("/api/estate").json()
    providers = {r["provider"] for r in e["rows"]}
    assert {"OVH", "Hetzner", "Own bare metal (colo)", "AWS", "GCP"} <= providers
    assert e["owned_monthly"] + e["cloud_monthly"] == e["total_monthly"] == c.get("/api/bills").json()["total_latest"]
    fsn = next(r for r in e["rows"] if r["cluster"] == "fsn-prod")
    assert fsn["nodes"] == 6 and fsn["vcpu"] == 6 * data.NODE_SIZE["vcpu"]
    aws = next(r for r in e["rows"] if r["platform"] == "aws")
    assert aws["workloads"] == 5 and aws["size"] == "5 instances"


def test_performance_flags_slow_ops_on_fsn_prod_and_surfaces_its_open_incident():
    perf = {x["id"]: x for x in c.get("/api/performance").json()}
    assert perf["fsn-prod"]["verdict"]["state"] == "investigate"
    assert perf["fsn-prod"]["slow_ops"] > 0
    assert perf["fsn-prod"]["hot_osd"].startswith("osd.19")
    assert perf["fsn-prod"]["open_incident"] == "INC-2317"
    assert perf["rbx-prod"]["verdict"]["state"] == "watch"
    assert perf["colo-dev"]["verdict"]["state"] == "healthy"


def test_performance_verdict_rules():
    base = {"slow_ops": 0, "commit_p95_ms": 10.0, "cpu_overcommit": 2.0}
    assert data.perf_verdict({**base, "slow_ops": 3})["state"] == "investigate"
    assert data.perf_verdict({**base, "commit_p95_ms": 30.0})["state"] == "degraded"
    assert data.perf_verdict({**base, "commit_p95_ms": 18.0})["state"] == "watch"
    assert data.perf_verdict({**base, "cpu_overcommit": 4.5})["state"] == "watch"
    assert data.perf_verdict(base)["state"] == "healthy"


def test_incident_detail_has_root_cause_timeline_and_runbook():
    d = c.get("/api/incidents/INC-2317").json()
    assert d["status"] == "open" and d["resolved"] is None
    assert d["root_cause"] and len(d["timeline"]) >= 4 and len(d["runbook"]) >= 4
    clusters = {x["id"] for x in c.get("/api/ceph").json()}
    for inc in c.get("/api/incidents").json():
        assert inc["cluster"] in clusters
    assert c.get("/api/incidents/NOPE").status_code == 404
    resolved = c.get("/api/incidents/INC-2298").json()
    assert resolved["status"] == "resolved" and resolved["resolved"]


def test_never_recommends_growing_or_shrinking_a_hot_workload():
    for w in c.get("/api/rightsizing").json():
        assert w["target_vcpu"] <= w["vcpu"] and w["target_mem_gb"] <= w["mem_gb"]
        if w["action"].startswith("keep (running hot"):
            assert w["saving"] == 0


def test_databases_keep_more_memory_headroom_than_stateless_workers():
    by = {w["id"]: w for w in c.get("/api/rightsizing").json()}
    pg = by["ovh-pg-replica-a"]
    assert pg["target_mem_gb"] >= pg["mem_gb"] * pg["mem_p95_pct"] / 100 / 0.6 - 4


def test_plan_on_cloud_reaches_the_invoice_and_plan_on_owned_hardware_does_not():
    cloud = c.post("/api/rightsizing/plan", json={"ids": ["aws-ci-runners", "aws-bastion"]}).json()
    assert cloud["on_next_invoice"] == cloud["paper_saving"] > 0
    owned = c.post("/api/rightsizing/plan", json={"ids": ["fsn-dev-replica-1", "fsn-dev-replica-2"]}).json()
    assert owned["paper_saving"] > 0 and owned["on_next_invoice"] == 0
    line = next(x for x in owned["lines"] if x["invoice"] == "Hetzner dedicated servers")
    assert line["projected"] == line["latest"] and line["freed_vcpu"] > 0 and "Flat bill" in line["note"]


def test_plan_ignores_duplicates_and_unknown_id_is_404():
    one = c.post("/api/rightsizing/plan", json={"ids": ["aws-bastion", "aws-bastion"]}).json()
    assert one["selected"] == ["aws-bastion"]
    assert c.post("/api/rightsizing/plan", json={"ids": ["nope"]}).status_code == 404


def test_past_changes_verdicts_follow_the_invoices():
    v = {p["change"]: p for p in c.get("/api/bills").json()["past_changes"]}
    assert v["Staging node pool 12 to 8 nodes"]["verdict"] == "verified on the bill"
    assert v["Analytics r6i.4xlarge to r6i.2xlarge"]["verdict"] == "not on the bill"
    assert data.verdict(100, 50) == "partly on the bill"


def test_every_past_change_before_matches_a_real_invoice_month():
    months = {line["invoice"]: line["amounts"] for line in c.get("/api/bills").json()["lines"]}
    for p in data.past_changes():
        assert p["invoice_before"] in months[p["invoice"]]

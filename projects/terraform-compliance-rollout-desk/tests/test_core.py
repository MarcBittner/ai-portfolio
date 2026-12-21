import pytest
from fastapi.testclient import TestClient

from tfdesk import compliance, drift, estate, pipeline, rollout
from tfdesk.api import app
from tfdesk.estate import IDS

client = TestClient(app)
FRAMEWORKS = ("HIPAA", "SOC 2", "ISO 27001")


def test_terraform_files_are_parsed_into_modules_and_resources():
    names = {m for m in estate.MODULES if m}
    assert names == {"network", "data", "cluster", "iam", "delivery"}
    assert len(estate.STATE) == 18
    by = {r["addr"]: r for r in estate.STATE}
    admin = by["module.network.aws_security_group.admin"]["attrs"]
    assert admin["ingress_cidr"] == "10.0.8.0/24" and admin["ingress_port"] == 22
    node = by["module.cluster.aws_eks_node_group.apps"]["attrs"]
    assert node["desired_size"] == 6
    sse = by["module.data.aws_s3_bucket_server_side_encryption_configuration.exports"]["attrs"]
    assert sse["sse_algorithm"] == "aws:kms"
    eks = by["module.cluster.aws_eks_cluster.main"]["attrs"]
    assert eks["endpoint_public_access"] is False and eks["endpoint_private_access"] is True
    policy = by["module.iam.aws_iam_role_policy.deployer"]["attrs"]["policy"]
    assert "eks:DescribeCluster" in policy and '"Action": "*"' not in policy
    db = by["module.data.aws_db_instance.imaging"]["attrs"]
    assert db["storage_encrypted"] is True and db["backup_retention_period"] == 14


def test_no_injection_is_clean_drift():
    d = drift.check([])
    assert d["clean"] and d["findings"] == []


def test_all_injections_found_and_sorted_by_severity():
    d = drift.check(IDS)
    assert {f["id"] for f in d["findings"]} == set(IDS)
    sev = [f["severity"] for f in d["findings"]]
    assert sev == sorted(sev, key=lambda s: {"high": 0, "medium": 1, "low": 2}[s])
    assert {f["id"] for f in d["findings"][:2]} == {"backup-short", "ssh-open"}


def test_unmanaged_is_import_and_scale_is_codify():
    by = {f["id"]: f for f in drift.check(IDS)["findings"]}
    assert by["orphan-bucket"]["kind"] == "unmanaged" and by["orphan-bucket"]["action"] == "import"
    assert by["nodes-scaled"]["action"] == "codify"
    assert "terraform import" in by["orphan-bucket"]["plan"]
    assert "do not let apply" in by["nodes-scaled"]["plan"]


def test_unknown_drift_id_rejected():
    with pytest.raises(drift.DriftError):
        drift.check(["nope"])


def test_clean_estate_passes_every_compliance_check():
    c = compliance.evaluate([])
    assert c["passed"] and c["findings"] == [] and c["checked"] == 18
    assert all(v["failed"] == 0 for v in c["by_framework"].values())


def test_compliance_maps_injections_to_three_framework_controls():
    c = compliance.evaluate(IDS)
    by_rule = {f["rule"]: f for f in c["findings"]}
    ssh = by_rule["net-admin-open"]
    assert ssh["severity"] == "high" and ssh["caused_by"] == "ssh-open"
    assert set(ssh["controls"]) == set(FRAMEWORKS) and all(ssh["controls"].values())
    assert set(by_rule["rds-backup"]["controls"]) == set(FRAMEWORKS)
    orphans = [f for f in c["findings"] if f["caused_by"] == "orphan-bucket"]
    assert {"s3-public", "s3-encryption", "s3-versioning"} <= {f["rule"] for f in orphans}
    assert by_rule["lb-access-logs"]["controls"]["HIPAA"] == "164.312(b)"
    assert not c["passed"] and c["blocking"] >= 4


def test_pipeline_gate_blocks_on_drift_and_high_findings():
    p = pipeline.run(IDS)
    statuses = {s["name"]: s["status"] for s in p["stages"]}
    assert statuses["policy gate (OPA / Conftest)"] == "blocked"
    assert statuses["sign image (cosign) and sync via Argo CD"] == "skipped"
    assert not p["gate"]["passed"]
    q = pipeline.run([])
    statuses = {s["name"]: s["status"] for s in q["stages"]}
    assert statuses["policy gate (OPA / Conftest)"] == "pass"
    assert statuses["sign image (cosign) and sync via Argo CD"] == "ready"
    assert q["gate"]["passed"]


def test_each_fix_removes_its_finding_and_all_fixes_reach_green():
    active = list(IDS)
    while active:
        fid = active[0]
        r = pipeline.fix(active, fid)
        assert r["fixed"] == fid and fid not in r["active"]
        assert r["remediation"]["file"].startswith("infra/")
        active = r["active"]
    assert r["pipeline"]["gate"]["passed"] and r["pipeline"]["drift"]["clean"]
    assert r["pipeline"]["compliance"]["findings"] == []


def test_fix_by_compliance_finding_id_and_unknown_fix():
    c = compliance.evaluate(IDS)
    hit = next(f for f in c["findings"] if f["rule"] == "net-admin-open")
    r = pipeline.fix(IDS, hit["id"])
    assert r["fixed"] == "ssh-open" and "ssh-open" not in r["active"]
    with pytest.raises(pipeline.FixError):
        pipeline.fix(IDS, "no-such-finding")
    with pytest.raises(pipeline.FixError):
        pipeline.fix([], "ssh-open")


def test_clean_canary_promotes_through_all_steps():
    r = rollout.run("canary", "clean")
    assert r["outcome"] == "promoted" and r["reached"] == 100
    assert [t["green_share"] for t in r["timeline"]] == [5, 25, 50, 100]


def test_error_spike_rolls_back_at_25_and_returns_traffic():
    r = rollout.run("canary", "errors")
    assert r["outcome"] == "rolled-back" and r["blast_radius_pct"] == 25
    assert r["timeline"][-1]["green_share"] == 0


def test_latency_regression_caught_at_50():
    r = rollout.run("canary", "latency")
    assert r["outcome"] == "rolled-back" and r["blast_radius_pct"] == 50


def test_small_sample_does_not_trigger_rollback_but_is_flagged():
    r = rollout.run("canary", "slow-leak")
    assert r["outcome"] == "promoted" and "warning" in r


def test_schema_runbook_says_forward_fix():
    r = rollout.run("canary", "schema")
    assert any("forward fix" in s for s in r["runbook"])


def test_bluegreen_exposes_all_traffic_before_rollback():
    r = rollout.run("bluegreen", "errors")
    assert r["outcome"] == "rolled-back" and r["blast_radius_pct"] == 100
    assert "blue_weight" in r["manifest"] and "aws_lb_listener_rule" in r["manifest"]


def test_canary_manifest_is_the_argo_rollout_file():
    r = rollout.run("canary", "clean")
    assert "kind: Rollout" in r["manifest"] and "error-rate-and-p95" in r["manifest"]
    assert rollout.run("canary", "errors")["blast_radius_pct"] < rollout.run("bluegreen", "errors")["blast_radius_pct"]


def test_deterministic_and_bad_inputs():
    assert rollout.run("canary", "errors") == rollout.run("canary", "errors")
    with pytest.raises(rollout.RolloutError):
        rollout.run("rolling", "clean")
    with pytest.raises(rollout.RolloutError):
        rollout.run("canary", "x")


def test_api_pipeline_fix_and_gated_release():
    assert client.get("/health").status_code == 200
    page = client.get("/").text
    assert "Terraform" in page and "HIPAA" in page and "SOC 2" in page and "ISO 27001" in page
    e = client.get("/api/estate").json()
    assert e["default_active"] == IDS and len(e["modules"]) == 6
    assert "terraform fmt -check" in e["ci_template"]
    assert client.post("/api/pipeline", json={"active": IDS}).json()["gate"]["passed"] is False
    fixed = client.post("/api/fix", json={"active": IDS, "id": "ssh-open"}).json()
    assert "ssh-open" not in fixed["active"]
    assert client.post("/api/fix", json={"active": IDS, "id": "zz"}).status_code == 400
    blocked = client.post("/api/release", json={"active": IDS, "strategy": "canary", "scenario": "errors"}).json()
    assert blocked["blocked"] is True and "CI/CD gate blocked" in blocked["message"]
    ok = client.post("/api/release", json={"active": [], "strategy": "canary", "scenario": "errors"}).json()
    assert ok["blocked"] is False and ok["outcome"] == "rolled-back"
    assert client.post("/api/pipeline", json={"active": ["zz"]}).status_code == 400
    assert client.post("/api/release", json={"active": [], "strategy": "a", "scenario": "b"}).status_code == 400

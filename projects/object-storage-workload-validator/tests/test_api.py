from osv import evaluate, plan, profile
from osv.samples import SAMPLES


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_analyze_offline_labels_itself(client):
    r = client.post("/api/analyze", json={"text": SAMPLES[1]["text"]}).json()
    assert r["model"]["ran"] is False and "no gateway" in r["model"]["label"]
    assert [c["id"] for c in r["criteria"]][:3] == ["integrity", "listing", "delete"]
    assert "object_lock" in [c["id"] for c in r["criteria"]]


def test_validate_media_is_ready(client):
    p = client.post("/api/analyze", json={"text": SAMPLES[2]["text"]}).json()["profile"]
    v = client.post("/api/validate", json=p).json()
    assert v["verdict"]["verdict"] == "ready" and v["evidence"] == []


def test_validate_backup_blocked_with_evidence(client):
    p = client.post("/api/analyze", json={"text": SAMPLES[1]["text"]}).json()["profile"]
    v = client.post("/api/validate", json=p).json()
    assert v["verdict"]["verdict"] == "blocked_on_product", [(r["id"], r["kind"], r["observed"][:150]) for r in v["rows"] if r["status"] == "fail"]
    assert set(v["verdict"]["product_gaps"]) == {"object_lock", "lifecycle", "kms_encryption"}
    assert all("501" in e["observed"] and e["workaround"] for e in v["evidence"])
    assert len(v["evidence"]) == 3


def test_validate_rejects_unknown_feature(client):
    p = client.post("/api/analyze", json={"text": SAMPLES[1]["text"]}).json()["profile"]
    p["features"].append("teleport")
    assert client.post("/api/validate", json=p).status_code == 422


def test_handover_template_numbers_come_from_facts(client):
    p = client.post("/api/analyze", json={"text": SAMPLES[0]["text"]}).json()["profile"]
    rows = client.post("/api/validate", json=p).json()["rows"]
    r = client.post("/api/handover", json={"profile": p, "rows": rows}).json()
    assert "versioning" in r["text"] and r["tier"] == "offline"


def test_verdict_distinguishes_gap_from_other_failure():
    gap = {"id": "versioning", "status": "fail", "kind": "product_gap"}
    cfg = {"id": "listing", "status": "fail", "kind": "configuration_or_workload"}
    ok = {"id": "delete", "status": "pass", "kind": ""}
    assert plan.verdict([ok, gap])["verdict"] == "blocked_on_product"
    assert plan.verdict([ok, gap, cfg])["verdict"] == "fix_and_rerun"
    assert plan.verdict([ok])["verdict"] == "ready"


def test_plan_only_lists_needed_criteria():
    ids = plan_ids = None
    ids = [i for i in plan.harness.plan_for(profile.extract("We keep 3 TB of invoices, 1 MB each, nothing special required."))]
    assert ids == ["integrity", "listing", "delete"] and plan_ids is None


def test_eval_gate_passes(endpoint):
    r = evaluate.run()
    assert r["gate_pass"] and r["harness"]["mismatches"] == 0

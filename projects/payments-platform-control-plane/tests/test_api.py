from fastapi.testclient import TestClient

from payments_platform import explain, llm
from payments_platform.api import app

c = TestClient(app)


def post(path, **body):
    return c.post(path, json=body)


def test_health_and_page():
    assert c.get("/health").json()["ok"] is True
    page = c.get("/").text
    assert "payments-platform-control-plane" in page and "CockroachDB" in page


def test_analyze_lists_ten_findings():
    r = post("/api/analyze").json()
    assert len(r["findings"]) == 10
    assert r["summary"]["metrics"]["burst_p99_ms"] == 426.5
    assert r["summary"]["burst"]["verdict"] == "FAIL"


def test_apply_without_approval_is_refused():
    r = post("/api/apply", change="ci_supply_chain", session="t-noapprove")
    assert r.status_code == 409
    assert c.get("/api/audit?session=t-noapprove").json()["audit"][0]["action"] == "refused"


def test_blocked_change_cannot_be_approved():
    r = post("/api/approve", change="upgrade:1.30", session="t-block")
    assert r.status_code == 422 and "vpc-cni" in r.json()["detail"]
    assert c.get("/api/audit?session=t-block").json()["audit"][0]["action"] == "refused"


def test_approve_then_apply_then_state_changes():
    s = "t-flow"
    assert post("/api/approve", change="crdb_zone", session=s).status_code == 200
    r = post("/api/apply", change="crdb_zone", session=s).json()
    assert r["applied"] == ["crdb_zone"]
    assert r["before"]["crdb_azs"] == 2 and r["after"]["crdb_azs"] == 3
    assert r["after"]["crdb_skew_pct"] == 24
    assert post("/api/apply", change="crdb_zone", session=s).status_code == 409
    nxt = post("/api/analyze", applied=r["applied"]).json()["findings"]
    assert not any(f["id"] == "crdb_zone" for f in nxt)
    acts = [e["action"] for e in c.get("/api/audit?session=" + s).json()["audit"]]
    assert acts == ["approved", "applied (simulated)", "refused"]


def test_unknown_change_rejected():
    assert post("/api/state", applied=["nope:x"]).status_code == 400
    assert post("/api/approve", change="addon:nope:1.0", session="t-x").status_code == 404


def test_burst_endpoint_before_and_after_eks_scale():
    r = post("/api/burst").json()["burst"]
    assert r["verdict"] == "FAIL" and r["p99_ms"] == 426.5 and len(r["stages"]) == 6
    r2 = post("/api/burst", applied=["eks_scale"]).json()["burst"]
    assert r2["dropped_pct"] == 0.0 and r2["p99_ms"] < r["p99_ms"] and r2["verdict"] == "FAIL"
    r3 = post("/api/burst", applied=["eks_scale", "crdb_zone", "redis_shards", "kafka_scale",
                                     "temporal_workers"]).json()["burst"]
    assert r3["verdict"] == "PASS" and r3["p99_ms"] <= 120


def test_goldenpath_endpoint():
    r = post("/api/goldenpath", service="ledger-svc", team="ledger", rps=600, p99_ms=90,
             engine="pulumi", features=["cockroachdb", "kafka"]).json()
    assert r["ok"] and "module \"ledger_svc\"" in r["terraform"]
    assert "PaymentsService(" in r["pulumi"] and "kafka=TopicArgs(" in r["pulumi"]
    assert "cockroachdb=DatabaseArgs" in r["pulumi"]
    assert post("/api/goldenpath", service="Bad Name", team="payments", rps=100, p99_ms=80).status_code == 400


def test_diagnose_sample_and_pasted():
    r = post("/api/diagnose", sample="auth-503").json()
    assert r["cause"] == "redis_maxclients" and r["explanation"]["source"].startswith("offline rules")
    own = post("/api/diagnose",
               logs="x\nkubelet: Container risk-worker terminated: OOMKilled\n").json()
    assert own["cause"] == "eks_oom" and own["evidence"][0]["line"] == 2
    assert post("/api/diagnose").status_code == 400
    assert post("/api/diagnose", sample="nope").status_code == 404


def test_eval_endpoint():
    assert c.get("/api/eval").json()["passed"] is True


def test_explain_validator_rejects_invented_numbers():
    rec = post("/api/analyze").json()["findings"][1]
    allowed = explain.allowed_numbers(rec)
    assert explain.valid(rec["rationale"], allowed)
    assert not explain.valid("This saves $999,999 per month.", allowed)
    assert not explain.valid("No numbers here.", allowed)


def test_explain_labels_offline_without_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = post("/api/explain", change="ci_supply_chain", use_llm=True).json()
    assert r["source"].startswith("offline rules")


def test_explain_uses_valid_model_reply_and_labels_tier(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply(
        "412 day old keys and 30 unsigned images: switch to OIDC.", "fallback", "small CPU model"))
    r = post("/api/explain", change="ci_supply_chain", use_llm=True).json()
    assert r["text"].startswith("412 day") and r["source"] == "small CPU model"


def test_explain_rejects_model_reply_with_new_numbers(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("Saves $77,777 monthly.", "free", "free model"))
    r = post("/api/explain", change="ci_supply_chain", use_llm=True).json()
    assert "412 days" in r["text"] and "rejected" in r["source"]

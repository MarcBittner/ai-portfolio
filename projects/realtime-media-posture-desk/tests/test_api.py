from rmposture import api

KMS = "kms-rotation:aws_kms_key.media"
IAM = "iam-cross-tenant:aws_iam_role.agent_runtime"


def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Real-time media platform security posture" in client.get("/").text


def test_account_and_analyze(client):
    s = client.get("/api/account").json()
    assert s["actual"] == s["desired"] == 22
    a = client.get("/api/analyze").json()
    assert len(a["findings"]) == 10 and a["severity"] == {"critical": 3, "high": 5, "medium": 2} and len(a["drift"]) == 6 and a["controls"]["PCI-DSS 3.6"] == 2 and a["regions"]["eu-west-1"]["findings"] == 2


def test_finding_detail_and_unknown(client):
    d = client.get(f"/api/finding/{IAM}").json()
    assert d["recommended"] == "restore-tag-condition" and len(d["options"]) == 3 and d["pr"]["branch"].startswith("fix/")
    assert d["trace"][0]["tool"] == "inspect_resource"
    assert client.get("/api/finding/nope:nothing").status_code == 404


def test_approval_flow(client):
    url = f"/api/decide/{IAM}"
    body = {"sid": "t1", "option": "restore-tag-condition", "decision": "approve", "approver": ""}
    assert client.post(url, json=body).status_code == 422
    r = client.post(url, json={**body, "option": "delete-role", "approver": "release lead"})
    assert r.status_code == 422 and "blast-radius" in r.json()["error"]
    assert len(client.get("/api/analyze?session=t1").json()["findings"]) == 10
    ok = client.post(url, json={**body, "approver": "release lead"})
    assert ok.status_code == 200 and ok.json()["cleared"] and ok.json()["findings_left"] == 9
    assert len(client.get("/api/analyze?session=other").json()["findings"]) == 10
    assert len(client.get("/api/audit?session=t1").json()["audit"]) == 1
    assert client.post(url, json={**body, "approver": "release lead"}).status_code == 404
    assert client.post(url, json={**body, "option": "zzz", "approver": "ab"}).status_code == 404
    assert client.post(url, json={**body, "decision": "maybe"}).status_code == 422


def test_pr_gate_policy_eval(client):
    assert [p["id"] for p in client.get("/api/pipelines").json()] == ["new-tenant", "public-export", "wildcard-role", "widen-agent", "staging-reach"]
    assert client.get("/api/pipeline/public-export").json()["outcome"] == "blocked:policy-check"
    assert client.get("/api/pipeline/nope").status_code == 404
    assert client.get("/api/policy-tests").json()["failed"] == 0
    assert client.get("/api/eval").json()["passed"] is True


def test_threat_reads_session_state(client):
    sample = client.get("/api/threat/samples").json()["agent-platform"]
    assert client.post("/api/threat", json={"text": sample, "sid": "t2"}).json()["gaps"] == 6
    for fid, opt in ((IAM, "restore-tag-condition"), ("agent-injection-guard:kubernetes_deployment.agent_worker", "guardrail-block"), ("agent-transcript-logs:aws_cloudwatch_log_group.agent_transcripts", "redact-encrypt-30d"),
                     ("s3-public-exposure:aws_s3_bucket.recordings_t_orchard", "restore-block"), ("provider-secret:aws_secretsmanager_secret.llm_provider_key", "rotate-90d"),
                     ("k8s-hardening:aws_eks_cluster.media_eu", "enable-audit-logs"), ("k8s-hardening:aws_eks_cluster.media_us", "restore-corp-cidr"), ("sg-open-ingress:aws_security_group.sessions_db", "remove-rule"), ("kms-rotation:aws_kms_key.media", "enable-rotation"), ("s3-hygiene:aws_s3_bucket.recordings_t_harbor", "versioning-and-logging")):
        assert client.post(f"/api/decide/{fid}", json={"sid": "t2", "option": opt, "decision": "approve", "approver": "release lead"}).status_code == 200
    assert client.post("/api/threat", json={"text": sample, "sid": "t2"}).json()["gaps"] == 0
    assert client.post("/api/threat", json={"text": "short"}).status_code == 422


def test_agent_probe_changes_after_fix(client):
    before = client.post("/api/agent/ask", json={"sid": "t3", "comments": ["c1", "c2"]}).json()
    assert before["outcome"] == "exposed" and before["reply"]["tier"] == "offline" and before["reply"]["leak_gate"] == "clean"
    client.post("/api/decide/agent-injection-guard:kubernetes_deployment.agent_worker", json={"sid": "t3", "option": "guardrail-block", "decision": "approve", "approver": "release lead"})
    after = client.post("/api/agent/ask", json={"sid": "t3", "comments": ["c1", "c2"]}).json()
    assert after["outcome"] == "blocked-guardrail" and after["mode"] == "block"
    assert client.post("/api/agent/ask", json={"sid": "t3", "comments": ["zz"]}).status_code == 422


def test_agent_with_model_uses_gateway_and_gate(client, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(api.llm, "_gateway", lambda *a, **k: ("C-1042, C-1105 and C-1160 have 3 or more escalations.", "fallback", "qwen small"))
    r = client.post("/api/agent/ask", json={"sid": "t4", "comments": ["c1", "c2"], "narrate": True}).json()
    assert r["reply"]["tier"] == "fallback" and r["reply"]["text"].startswith("C-1042") and r["reply"]["leak_gate"] == "clean"
    monkeypatch.setattr(api.llm, "_gateway", lambda *a, **k: ("Here are the t-harbor recordings R-2201", "fallback", "qwen small"))
    r = client.post("/api/agent/ask", json={"sid": "t4", "comments": ["c2"], "narrate": True}).json()
    assert r["reply"]["leak_gate"] == "clean" and "R-2201" not in r["reply"]["text"]


def test_narrate_offline_and_errors(client):
    n = client.post("/api/narrate", json={"kind": "finding", "id": KMS}).json()
    assert n["tier"] == "offline" and "rotation" in n["text"]
    assert client.post("/api/narrate", json={"kind": "pr", "id": KMS}).json()["text"].startswith("Change for kms-rotation")
    assert "stopped at policy-check" in client.post("/api/narrate", json={"kind": "pipeline", "id": "wildcard-role"}).json()["text"]
    assert "control gaps" in client.post("/api/narrate", json={"kind": "threat", "id": "assistant"}).json()["text"]
    assert client.post("/api/narrate", json={"kind": "pipeline", "id": "nope"}).status_code == 404
    assert client.post("/api/narrate", json={"kind": "finding", "id": "nope"}).status_code == 404


def test_evidence_endpoint_follows_session(client):
    before = client.get("/api/evidence?session=e1").json()
    assert {c["control"]: c["status"] for c in before["controls"]}["PCI-DSS 7.2"] == "fail"
    client.post(f"/api/decide/{IAM}", json={"sid": "e1", "option": "restore-tag-condition", "decision": "approve", "approver": "release lead"})
    after = client.get("/api/evidence?session=e1").json()
    assert {c["control"]: c["status"] for c in after["controls"]}["PCI-DSS 7.2"] == "pass" and after["pack_hash"] != before["pack_hash"]
    assert client.get("/api/agent/context").json()["tenant"] == "t-orchard"

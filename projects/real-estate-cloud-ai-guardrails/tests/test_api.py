from secbase import api

SSH = "net-exposure:security_group.bastion_ssh_temp"
LLM = "llm-resident-data:llm_app.insights_assistant"


def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Secure-by-design cloud and AI platform guardrails" in client.get("/").text


def test_site_and_analyze(client):
    s = client.get("/api/site").json()
    assert s["actual"] == s["desired"] + 1 == 20
    a = client.get("/api/analyze").json()
    assert len(a["findings"]) == 7 and a["severity"] == {"critical": 3, "high": 3, "medium": 1} and len(a["drift"]) == 5
    assert a["owners"]["data-platform"] == 3 and len(a["families"]) == 6


def test_finding_detail_and_unknown(client):
    d = client.get(f"/api/finding/{SSH}").json()
    assert d["recommended"] == "remove-rule" and len(d["options"]) == 3 and d["pr"]["branch"].startswith("fix/")
    assert [t["tool"] for t in d["trace"]][0] == "inspect_resource"
    assert client.get("/api/finding/nope:nothing").status_code == 404


def test_approval_flow(client):
    url = f"/api/decide/{SSH}"
    body = {"sid": "t1", "option": "remove-rule", "decision": "approve", "approver": ""}
    assert client.post(url, json=body).status_code == 422
    r = client.post(url, json={**body, "option": "drop-all-admin-rules", "approver": "release lead"})
    assert r.status_code == 422 and "blast-radius" in r.json()["error"]
    assert len(client.get("/api/analyze?session=t1").json()["findings"]) == 7
    ok = client.post(url, json={**body, "approver": "release lead"})
    assert ok.status_code == 200 and ok.json()["cleared"] and ok.json()["findings_left"] == 6
    assert len(client.get("/api/analyze?session=t1").json()["findings"]) == 6
    assert len(client.get("/api/analyze?session=other").json()["findings"]) == 7
    assert len(client.get("/api/audit?session=t1").json()["audit"]) == 1
    assert client.post(url, json={**body, "approver": "release lead"}).status_code == 404
    assert client.post(url, json={**body, "option": "zzz", "approver": "ab"}).status_code == 404
    assert client.post(url, json={**body, "decision": "maybe"}).status_code == 422


def test_blocked_assistant_option_and_guarded_option(client):
    url = f"/api/decide/{LLM}"
    base = {"sid": "t2", "decision": "approve", "approver": "release lead"}
    assert client.post(url, json={**base, "option": "disable-assistant"}).status_code == 422
    assert client.post(url, json={**base, "option": "redact-and-guard"}).status_code == 200


def test_pipelines_policy_eval(client):
    assert [p["id"] for p in client.get("/api/pipelines").json()] == ["clean", "bad-module", "provider-surprise"]
    assert client.get("/api/pipeline/bad-module").json()["outcome"] == "blocked:policy-tests"
    assert client.get("/api/pipeline/nope").status_code == 404
    assert client.get("/api/policy-tests").json()["failed"] == 0
    assert client.get("/api/eval").json()["passed"] is True


def test_narrate_offline_and_errors(client):
    n = client.post("/api/narrate", json={"kind": "finding", "id": SSH}).json()
    assert n["tier"] == "offline" and "Admin or internal port" in n["text"]
    p = client.post("/api/narrate", json={"kind": "pr", "id": LLM}).json()
    assert "Plan:" in p["text"]
    assert client.post("/api/narrate", json={"kind": "pipeline", "id": "provider-surprise"}).json()["text"].startswith("Environment run")
    assert client.post("/api/narrate", json={"kind": "pipeline", "id": "x"}).status_code == 404
    assert client.post("/api/narrate", json={"kind": "pr", "id": LLM, "option": "zzz"}).status_code == 404
    assert api.LEDGER is not None

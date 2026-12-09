def test_health_and_index(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "BYOC install preflight" in client.get("/").text


def test_review_unknown_bad_and_oversize(client):
    assert client.post("/api/review", json={"scenario": "regulated-bank"}).json()["findings"]
    assert client.post("/api/review", json={"scenario": "nope"}).status_code == 404
    r = client.post("/api/review", json={"text": "install: x"})
    assert r.status_code == 422 and "error" in r.json()
    assert client.post("/api/review", content="x" * 200_000, headers={"content-type": "application/json"}).status_code == 413


def test_summary_template_without_gateway(client):
    j = client.post("/api/summary", json={"scenario": "regulated-bank"}).json()
    assert j["tier"] == "offline" and "8 of 9 checks failed" in j["text"]


def test_request_flow_over_http(client):
    h = client.post("/api/review", json={"scenario": "regulated-bank"}).json()["proposed"]["hash"]
    assert client.post("/api/request-changes", json={"scenario": "regulated-bank", "plan_hash": h}).status_code == 422
    assert client.post("/api/request-changes", json={"scenario": "regulated-bank", "approver": "Dana", "plan_hash": "x"}).status_code == 409
    ok = client.post("/api/request-changes", json={"scenario": "regulated-bank", "approver": "Dana", "plan_hash": h})
    assert ok.status_code == 200 and ok.json()["sent"] is False
    assert client.get("/api/eval").json()["passed"]

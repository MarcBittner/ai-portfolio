def test_health_and_index(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Multi-model reliability desk" in client.get("/").text


def test_review_unknown_bad_and_oversize(client):
    assert client.post("/api/review", json={"scenario": "provider-outage"}).json()["findings"]
    assert client.post("/api/review", json={"scenario": "nope"}).status_code == 404
    r = client.post("/api/review", json={"text": "slo: x"})
    assert r.status_code == 422 and "error" in r.json()
    assert client.post("/api/review", content="x" * 200_000, headers={"content-type": "application/json"}).status_code == 413


def test_summary_template_without_gateway(client):
    j = client.post("/api/summary", json={"scenario": "provider-outage"}).json()
    assert j["tier"] == "offline" and "Burn rate is 17.0" in j["text"]


def test_scenarios_and_eval(client):
    assert len(client.get("/api/scenarios").json()["scenarios"]) == 3
    assert client.get("/api/scenario/healthy-service").json()["text"].startswith("title:")
    assert client.get("/api/scenario/nope").status_code == 404
    assert client.get("/api/eval").json()["passed"]

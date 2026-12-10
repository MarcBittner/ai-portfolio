def test_health_and_page(client):
    assert client.get("/health").json() == {"ok": True}
    assert "Family alert delivery desk" in client.get("/").text


def test_simulate_and_family_status(client):
    body = {"scenario": "app_outage", "changes": []}
    assert client.post("/api/simulate", json=body).json()["summary"]["meets_slo"] is False
    d = client.post("/api/families?status=missed", json=body).json()
    assert d["total"] > 1000
    assert d["rows"][0]["steps"][0]["what"] == "provider rejected the send"


def test_approval_blocks_a_plan_that_misses(client):
    r = client.post("/api/approve", json={"scenario": "carrier", "changes": []})
    assert r.status_code == 409
    ok = client.post("/api/approve", json={"scenario": "carrier", "changes": ["backup_carrier"]})
    assert ok.json()["audit"][-1]["applied"] == "simulated"


def test_bad_input(client):
    assert client.post("/api/simulate", json={"scenario": "nope"}).status_code == 404
    bad = {"scenario": "quiet", "changes": ["rm"]}
    assert client.post("/api/simulate", json=bad).status_code == 422


def test_model_calls_are_rate_limited(client):
    codes = [client.post("/api/brief", json={"scenario": "quiet"}).status_code for _ in range(11)]
    assert codes[-1] == 429

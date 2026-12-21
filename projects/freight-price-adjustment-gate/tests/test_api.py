def test_health(client):
    assert client.get("/health").json() == {"ok": True}


def test_blocked_adjustment_never_runs(client):
    r = client.post("/api/run", json={"adjustment": "human-cut-all"})
    assert r.status_code == 422
    assert any(c["rule"] == "margin floor" for c in r.json()["detail"]["blocked"])


def test_run_measures_and_keeps_a_good_adjustment(client):
    for _ in range(3):
        r = client.post("/api/run", json={"adjustment": "human-lift-la-phx", "events": 600}).json()
    assert r["verdict"] == "keep"
    assert r["treatment"]["n"] > 60 and r["control"]["n"] > 60
    d = client.post("/api/decide", json={"adjustment": "human-lift-la-phx", "approve": True})
    assert d.status_code == 200 and client.get("/api/audit").json()[-1]["decision"] == "approved"


def test_approval_refused_without_a_keep_verdict(client):
    client.post("/api/run", json={"adjustment": "human-cut-sea-boi", "events": 20})
    r = client.post("/api/decide", json={"adjustment": "human-cut-sea-boi", "approve": True})
    assert r.status_code == 409


def test_metrics_expose_stage_histograms(client):
    client.post("/api/run", json={"adjustment": "ai-lift-chi-dal", "events": 50})
    text = client.get("/metrics").text
    assert 'freight_stage_seconds_count{stage="price"}' in text and "freight_queue_depth" in text

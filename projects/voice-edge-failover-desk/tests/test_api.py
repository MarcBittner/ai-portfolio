def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Voice edge failover desk" in client.get("/").text


def test_triage_and_config(client):
    t = client.get("/api/triage/sbc-memory-leak").json()
    assert t["recommended"] == "drain-and-shift" and t["breaches"] and t["burn_rate"] == 37.5
    r = client.post("/api/config", json={"incident": "sbc-memory-leak", "option": "drain-and-shift"})
    assert r.status_code == 200 and r.json()["commands"]
    assert client.post("/api/config", json={"incident": "sbc-memory-leak", "option": "kill-region"}).status_code == 409
    assert client.get("/api/triage/nope").status_code == 404


def test_narrate_offline_is_labelled(client):
    n = client.post("/api/narrate", json={"incident": "turn-relay-saturation"}).json()
    assert n["tier"] == "offline" and "deterministic" in n["label"] and "Recommended" in n["text"]

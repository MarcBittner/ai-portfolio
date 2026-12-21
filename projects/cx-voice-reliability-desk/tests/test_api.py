def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    page = client.get("/").text
    assert "CX voice reliability desk" in page and "synthetic" in page


def test_triage_and_config(client):
    t = client.get("/api/triage/sbc-memory-leak").json()
    assert t["recommended"] == "drain-and-shift" and t["breaches"] and t["burn_rate"] == 37.5
    assert t["usage"]["sessions"]["ai"] > 0
    r = client.post("/api/config", json={"incident": "sbc-memory-leak", "option": "drain-and-shift"})
    assert r.status_code == 200 and r.json()["commands"]
    assert client.post("/api/config", json={"incident": "sbc-memory-leak", "option": "kill-region"}).status_code == 409
    assert client.get("/api/triage/nope").status_code == 404


def test_dependencies_and_drill(client):
    d = client.get("/api/dependencies").json()
    assert "session-store" in d["spofs"]
    ok = client.post("/api/drill", json={"dependency": "turn-relays"})
    assert ok.status_code == 200 and ok.json()["status"] == "holds"
    bad = client.post("/api/drill", json={"dependency": "dns-gslb"})
    assert bad.json()["status"] == "fails" and len(bad.json()["blast_radius"]["regions"]) == 3
    assert client.post("/api/drill", json={"dependency": "nope"}).status_code == 404


def test_narrate_offline_is_labelled(client):
    n = client.post("/api/narrate", json={"incident": "turn-relay-saturation"}).json()
    assert n["tier"] == "offline" and "deterministic" in n["label"] and "Recommended" in n["text"]

def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Outage replay pilot workbench" in client.get("/").text


def test_replay_and_scenarios(client):
    assert len(client.get("/api/scenarios").json()) == 4
    tools = client.get("/api/profiles").json()["presets"]["fintech-k8s"]["tools"]
    r = client.post("/api/replay", json={"scenario": "connection-pool-shrunk", "tools": tools})
    assert r.status_code == 200
    assert r.json()["ticks"][-1]["verdict"] == "cause"
    assert client.post("/api/replay", json={"scenario": "nope", "tools": []}).status_code == 404


def test_narrate_falls_back_without_gateway(client):
    tools = client.get("/api/profiles").json()["presets"]["fintech-k8s"]["tools"]
    r = client.post("/api/replay/narrate", json={"scenario": "cache-ttl-flag", "tools": tools,
                                                "minutes": 10})
    assert r.status_code == 200
    j = r.json()
    assert j["source"] == "deterministic" and "[C3]" in j["text"]


def test_narrate_conflict_when_no_cause(client):
    r = client.post("/api/replay/narrate", json={"scenario": "latency-blip", "tools": [],
                                                "minutes": 10})
    assert r.status_code == 409


def test_plan_and_note(client):
    tools = client.get("/api/profiles").json()["presets"]["marketplace-logs"]["tools"]
    p = client.post("/api/plan", json={"tools": tools}).json()
    assert p["checklist"] and p["success_criteria"]
    n = client.post("/api/plan/note", json={"tools": tools}).json()
    assert n["source"] == "deterministic" and "[P" in n["text"]


def test_eval_endpoint(client):
    j = client.get("/api/eval").json()
    assert j["passed"] and "latency-blip" in j["table"]

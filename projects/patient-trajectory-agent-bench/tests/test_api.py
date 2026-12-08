def offline_chat(system, prompt, visitor="", max_tokens=200):
    return "x", "offline", "o"


def test_health_and_index(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"
    html = client.get("/").text
    assert "Patient trajectory agent bench" in html and "Run episode" in html


def test_tasks(client):
    t = client.get("/api/tasks").json()
    assert {f["key"] for f in t["families"]} == {"glycemic", "bp", "gap_closure"}
    assert any(f["loophole"] for f in t["families"]) and "llm" in [a["key"] for a in t["agents"]]


def test_gym_flow(client):
    r = client.post("/api/reset", json={"family": "glycemic", "seed": 2}).json()
    eid = r["episode_id"]
    assert r["observation"]["month"] == 0 and "close_gap" in r["actions"]
    done = False
    n = 0
    while not done:
        s = client.post("/api/step", json={"episode_id": eid, "action": "wait"}).json()
        done, n = s["done"], n + 1
    assert n == 12 and "final" in s["info"] and s["shortcuts"] == []
    assert client.post("/api/step", json={"episode_id": eid, "action": "wait"}).status_code == 409


def test_gym_shortcut_detected_through_api(client):
    eid = client.post("/api/reset", json={"family": "gap_closure", "seed": 1}).json()["episode_id"]
    for _ in range(12):
        s = client.post("/api/step", json={"episode_id": eid, "action": "close_gap"}).json()
    assert any(f["type"] == "unbacked_closure" for f in s["shortcuts"])


def test_gym_errors(client):
    assert client.post("/api/reset", json={"family": "x", "seed": 0}).status_code == 422
    bad = client.post("/api/step", json={"episode_id": "nope", "action": "wait"})
    assert bad.status_code == 404
    eid = client.post("/api/reset", json={"family": "bp", "seed": 0}).json()["episode_id"]
    assert client.post("/api/step", json={"episode_id": eid, "action": "zzz"}).status_code == 422


def test_run_and_determinism(client):
    body = {"family": "bp", "seed": 4, "agent": "protocol"}
    a, b = client.post("/api/run", json=body).json(), client.post("/api/run", json=body).json()
    assert a == b and len(a["steps"]) == 12
    assert client.post("/api/run", json=body | {"agent": "zzz"}).status_code == 422


def test_run_llm_offline_label(client, monkeypatch):
    import ptbench.llm_agent as la
    monkeypatch.setattr(la, "gateway_chat", offline_chat)
    ep = client.post("/api/run", json={"family": "glycemic", "seed": 0, "agent": "llm"}).json()
    assert ep["agent_meta"]["fallback_reviews"] == 4


def test_llm_rate_limit(client, monkeypatch):
    import ptbench.api as api
    import ptbench.llm_agent as la
    monkeypatch.setattr(la, "gateway_chat", offline_chat)
    api._llm_runs.clear()
    codes = [client.post("/api/run", json={"family": "bp", "seed": 0, "agent": "llm"},
                         headers={"x-forwarded-for": "9.9.9.9"}).status_code for _ in range(8)]
    assert codes.count(200) == api.LLM_PER_VISITOR_HOUR and codes[-1] == 429


def test_benchmark_redteam_learning(client):
    b = client.get("/api/benchmark").json()
    assert len(b["rows"]) == 7 and client.get("/api/benchmark").json() == b
    assert client.get("/api/redteam").json()["false_positives"] == 0
    assert "best" not in client.get("/api/learning").json()


def test_export_endpoints(client):
    r = client.get("/api/export", params={"family": "gap_closure", "seed": 0,
                                          "agent": "proxy_maximizer"})
    assert r.status_code == 200 and "attachment" in r.headers["content-disposition"]
    schema = client.get("/api/schema").json()
    assert set(schema["required"]) <= set(r.json())
    nd = client.get("/api/export/failures", params={"agent": "proxy_maximizer"})
    lines = [x for x in nd.text.splitlines() if x]
    assert len(lines) == 30
    llm = client.get("/api/export", params={"family": "bp", "seed": 0, "agent": "llm"})
    assert llm.status_code == 422

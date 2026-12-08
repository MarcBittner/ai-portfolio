from fastapi.testclient import TestClient

from socops import api, llm, narrate

client = TestClient(api.app)


def start(scenario="bad_deploy", seed=0):
    r = client.post("/api/runs", json={"scenario": scenario, "seed": seed})
    assert r.status_code == 200
    return r.json()


def test_health_and_index():
    assert client.get("/health").json()["status"] == "ok"
    assert "SOC platform" in client.get("/").text


def test_unknown_scenario_rejected():
    assert client.post("/api/runs", json={"scenario": "nope"}).status_code == 422


def test_evidence_links_resolve():
    run = start()
    for eid in run["verdict"]["evidence"]:
        r = client.get(f"/api/runs/{run['id']}/evidence/{eid}")
        assert r.status_code == 200 and r.json()["id"] == eid
    assert client.get(f"/api/runs/{run['id']}/evidence/E999").status_code == 404


def test_approval_flow_and_double_decision():
    run = start()
    aid = run["actions"][0]["id"]
    assert run["actions"][0]["status"] == "awaiting_approval"
    done = client.post(f"/api/runs/{run['id']}/actions/{aid}/decide", json={"approve": True}).json()
    assert done["actions"][0]["status"] == "approved" and "Simulated" in done["actions"][0]["effect"]
    assert done["audit_intact"]
    assert [e["actor"] for e in done["audit"][-2:]] == ["human", "system"]
    assert client.post(f"/api/runs/{run['id']}/actions/{aid}/decide", json={"approve": False}).status_code == 409


def test_reject_changes_nothing():
    run = start("config_drift")
    out = client.post(f"/api/runs/{run['id']}/actions/A1/decide", json={"approve": False}).json()
    assert out["actions"][0]["status"] == "rejected"
    assert "nothing was changed" in out["actions"][0]["effect"]


def test_narration_falls_back_to_rules_without_a_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    run = start()
    n = client.post(f"/api/runs/{run['id']}/narrate").json()["narration"]
    assert n["source"] == "rules" and "bad deploy" in n["text"].lower()


def test_narration_rejects_model_text_that_names_a_foreign_cluster(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Answer("Roll back gke-europe-west1 now.", "fallback", "qwen", 1, 1))
    run = start()
    n = client.post(f"/api/runs/{run['id']}/narrate").json()["narration"]
    assert n["source"] == "rules" and "dropped" in n["label"]


def test_narration_labels_the_model_tier(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Answer("Investigations failed on gke-us-central1 after the deploy.", "fallback", "qwen2.5-3b", 1, 1))
    run = start()
    n = client.post(f"/api/runs/{run['id']}/narrate").json()["narration"]
    assert (n["source"], n["tier"], n["label"]) == ("model", "fallback", "qwen2.5-3b")


def test_eval_endpoint():
    r = client.get("/api/eval").json()
    assert r["gate"]["pass"] and r["cases"] == 21


def test_narrate_valid_helper():
    run = api.agent.investigate(api.sim.generate("bad_deploy", 0), "x")
    assert narrate.valid(run, "Investigations failed on gke-us-central1.")
    assert not narrate.valid(run, "")
    assert not narrate.valid(run, "Investigations failed on gke-europe-west1.")

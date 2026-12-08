from fastapi.testclient import TestClient

from firstresp import api, llm, narrate

client = TestClient(api.app)


def start(scenario="bad_deploy", seed=0):
    r = client.post("/api/runs", json={"scenario": scenario, "seed": seed})
    assert r.status_code == 200
    return r.json()


def test_health_and_index():
    assert client.get("/health").json()["status"] == "ok"
    assert "first responder" in client.get("/").text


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
    assert n["source"] == "rules" and "bad release" in n["text"].lower()


def test_narration_rejects_model_text_that_names_a_foreign_cell(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Answer("Roll back k8s-ci-z now.", "fallback", "qwen", 1, 1))
    run = start()
    n = client.post(f"/api/runs/{run['id']}/narrate").json()["narration"]
    assert n["source"] == "rules" and "dropped" in n["label"]


def test_narration_labels_the_model_tier(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Answer("Job failures rose in k8s-ci-a after the runner upgrade.", "fallback", "qwen2.5-3b", 1, 1))
    run = start()
    n = client.post(f"/api/runs/{run['id']}/narrate").json()["narration"]
    assert (n["source"], n["tier"], n["label"]) == ("model", "fallback", "qwen2.5-3b")


def test_eval_endpoint():
    r = client.get("/api/eval").json()
    assert r["gate"]["pass"] and r["cases"] == 21


def test_narrate_valid_helper():
    run = api.agent.investigate(api.sim.generate("bad_deploy", 0), "x")
    assert narrate.valid(run, "Job failures rose in k8s-ci-a.")
    assert not narrate.valid(run, "")


def test_automation_endpoint_returns_runbook_and_rule_for_every_scenario():
    for scenario in api.sim.SCENARIOS:
        run = start(scenario)
        auto = client.get(f"/api/runs/{run['id']}/automation").json()
        assert "## Mitigate" in auto["runbook_md"]
        assert (auto["alert_rule"] is None) == (scenario == "ambiguous")


def test_merge_request_proposal_waits_for_approval_and_is_single():
    run = start("dependency_failure")
    out = client.post(f"/api/runs/{run['id']}/automation/propose").json()
    mr = out["actions"][-1]
    assert mr["tool"] == "open_merge_request" and mr["status"] == "awaiting_approval"
    assert client.post(f"/api/runs/{run['id']}/automation/propose").status_code == 409
    done = client.post(f"/api/runs/{run['id']}/actions/{mr['id']}/decide", json={"approve": True}).json()
    assert "Simulated" in done["actions"][-1]["effect"] and done["audit_intact"]

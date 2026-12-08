from fastapi.testclient import TestClient

from orr import api, llm, narrate

client = TestClient(api.app)


def review(sid="edge-function-runtime"):
    r = client.post("/api/reviews", json={"service": sid})
    assert r.status_code == 200
    return r.json()


def incident(scenario="bad_deploy", seed=0):
    r = client.post("/api/runs", json={"scenario": scenario, "seed": seed})
    assert r.status_code == 200
    return r.json()


def test_health_and_index():
    assert client.get("/health").json()["status"] == "ok"
    assert "readiness" in client.get("/").text


def test_services_list_has_verdicts_and_budget_state():
    rows = {s["id"]: s for s in client.get("/api/services").json()["services"]}
    assert len(rows) == 6 and rows["edge-function-runtime"]["verdict"] == "not ready" and rows["realtime-fanout"]["budget"] == "red"


def test_unknown_service_and_scenario_rejected():
    assert client.post("/api/reviews", json={"service": "nope"}).status_code == 422
    assert client.post("/api/runs", json={"scenario": "nope"}).status_code == 422


def test_review_evidence_links_resolve_over_http():
    r = review()
    for item in r["review"]["items"]:
        for e in item["evidence"]:
            assert client.get(f"/api/evidence/{e}").status_code == 200
    for g in r["gaps"]:
        for p in g["postmortems"]:
            assert client.get(f"/api/evidence/{p['id']}").status_code == 200
    assert client.get("/api/evidence/edge-function-runtime/nothing").status_code == 404


def test_every_change_waits_for_approval_then_is_audited():
    r = review()
    assert r["actions"] and all(a["status"] == "awaiting_approval" for a in r["actions"])
    done = client.post(f"/api/runs/{r['id']}/actions/A1/decide", json={"approve": True}).json()
    assert done["actions"][0]["status"] == "approved" and "Simulated" in done["actions"][0]["effect"]
    assert [e["actor"] for e in done["audit"][-2:]] == ["human", "system"] and done["audit_intact"]
    assert client.post(f"/api/runs/{r['id']}/actions/A1/decide", json={"approve": False}).status_code == 409


def test_all_action_effects_render_for_every_tool():
    seen = set()
    for sid in ("edge-function-runtime", "object-storage-api"):
        r = review(sid)
        for a in r["actions"]:
            out = client.post(f"/api/runs/{r['id']}/actions/{a['id']}/decide", json={"approve": True}).json()
            assert out["actions"][int(a["id"][1:]) - 1]["effect"].startswith("Simulated")
            seen.add(a["tool"])
    for sc in ("bad_deploy", "config_drift", "saturation", "dependency_failure", "noisy_alert"):
        r = incident(sc)
        for a in r["actions"]:
            assert client.post(f"/api/runs/{r['id']}/actions/{a['id']}/decide", json={"approve": True}).json()["audit_intact"]
            seen.add(a["tool"])
    assert seen == set(api.EFFECT)


def test_reject_changes_nothing():
    r = incident("config_drift")
    out = client.post(f"/api/runs/{r['id']}/actions/A1/decide", json={"approve": False}).json()
    assert out["actions"][0]["status"] == "rejected" and "nothing was changed" in out["actions"][0]["effect"]


def test_incident_evidence_and_series():
    r = incident()
    for e in r["verdict"]["evidence"]:
        assert client.get(f"/api/runs/{r['id']}/evidence/{e}").json()["id"] == e
    assert client.get(f"/api/runs/{r['id']}/evidence/E99").status_code == 404
    s = client.get(f"/api/runs/{r['id']}/series", params={"metric": "error_pct"}).json()
    assert len(s["values"]) == 45 and s["onset"] > 15
    assert client.get(f"/api/runs/{r['id']}/series", params={"metric": "nope"}).status_code == 404


def test_maturity_and_eval_gate():
    m = client.get("/api/maturity").json()
    assert {p["check"] for p in m["repeat_patterns"]} == {"ALT4", "CAP2", "CAP4", "DEG2", "DEG4"}
    assert client.get("/api/eval").json()["gate"]["pass"] is True


def test_narration_rules_without_a_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    n = client.post(f"/api/runs/{review()['id']}/narrate").json()["narration"]
    assert n["source"] == "rules" and "not ready" in n["text"]
    n2 = client.post(f"/api/runs/{incident()['id']}/narrate").json()["narration"]
    assert n2["source"] == "rules" and "bad release" in n2["text"].lower()


def test_model_text_is_used_when_it_names_only_known_things(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Answer("Edge function runtime is not ready; ALT1 and CAP1 block launch.", "fallback", "qwen", 1, 1))
    n = client.post(f"/api/runs/{review()['id']}/narrate").json()["narration"]
    assert n["source"] == "model" and n["tier"] == "fallback"


def test_model_text_with_foreign_id_or_number_is_dropped(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    for bad in ("Fix DEG6 first.", "The score is 99.", "Check backup-scheduler too."):
        monkeypatch.setattr(llm, "chat", lambda *a, _b=bad, **k: llm.Answer(_b, "fallback", "qwen", 1, 1))
        n = client.post(f"/api/runs/{review()['id']}/narrate").json()["narration"]
        assert n["source"] == "rules" and "dropped" in n["label"]


def test_offline_gateway_tier_falls_back_with_a_label(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")

    def boom(*a, **k):
        raise llm.LLMUnavailable("gateway answered from its offline tier")

    monkeypatch.setattr(llm, "chat", boom)
    n = client.post(f"/api/runs/{review()['id']}/narrate").json()["narration"]
    assert n["source"] == "rules" and "offline tier" in n["label"]


def test_valid_rejects_empty_and_long_text():
    assert not narrate.valid("Service x", "") and not narrate.valid("Service x", "a" * 600)

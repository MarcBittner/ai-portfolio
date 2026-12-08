from fastapi.testclient import TestClient

from iacreview import api

client = TestClient(api.app)


def start(scenario="db_replace", seed=0):
    r = client.post("/api/reviews", json={"scenario": scenario, "seed": seed})
    assert r.status_code == 200
    return r.json()


def test_health_and_index():
    assert client.get("/health").json()["status"] == "ok"
    assert "Pulumi preview" in client.get("/").text


def test_scenarios_and_unknown_rejected():
    s = client.get("/api/scenarios").json()
    assert len([x for x in s["scenarios"] if x["guided"]]) == 4
    assert client.post("/api/reviews", json={"scenario": "nope"}).status_code == 422
    assert client.post("/api/reviews", json={"scenario": "db_replace", "seed": 7}).status_code == 422


def test_evidence_resolves():
    rev = start("hpa_undersized")
    for eid in rev["findings"][0]["evidence"]:
        assert client.get(f"/api/reviews/{rev['id']}/evidence/{eid}").json()["id"] == eid
    assert client.get(f"/api/reviews/{rev['id']}/evidence/E99").status_code == 404


def test_blocked_change_cannot_be_approved():
    rev = start("db_replace")
    r = client.post(f"/api/reviews/{rev['id']}/decide", json={"approve": True, "acknowledged": ["F1"]})
    assert r.status_code == 409
    assert client.get(f"/api/reviews/{rev['id']}").json()["action"]["status"] == "blocked"


def test_conditions_must_be_acknowledged_then_apply_is_simulated():
    rev = start("secret_plain")
    path = f"/api/reviews/{rev['id']}/decide"
    assert client.post(path, json={"approve": True}).status_code == 422
    done = client.post(path, json={"approve": True, "acknowledged": ["F1"]}).json()
    assert done["action"]["status"] == "applied" and "Simulated" in done["action"]["effect"]
    assert done["audit_intact"] and [e["actor"] for e in done["audit"][-2:]] == ["human", "system"]
    assert client.post(path, json={"approve": False}).status_code == 409


def test_clean_change_needs_no_conditions_and_reject_changes_nothing():
    rev = start("benign_lookalikes")
    assert rev["verdict"]["decision"] == "apply" and rev["action"]["conditions"] == []
    done = client.post(f"/api/reviews/{rev['id']}/decide", json={"approve": False}).json()
    assert done["action"]["status"] == "rejected" and "nothing was changed" in done["action"]["effect"]


def test_narrate_without_gateway_is_labelled_rules():
    rev = start()
    n = client.post(f"/api/reviews/{rev['id']}/narrate").json()["narration"]
    assert n["source"] == "rules" and "no model" in n["label"]


def test_eval_endpoint():
    assert client.get("/api/eval").json()["gate"]["pass"]

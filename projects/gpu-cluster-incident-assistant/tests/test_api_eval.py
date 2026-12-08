import pytest
from fastapi.testclient import TestClient

from gpu_incident import evaluate
from gpu_incident.api import app

c = TestClient(app)
S = {"x-session": "t1"}


@pytest.fixture(autouse=True)
def nogw(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def test_health_and_index():
    assert c.get("/health").json()["status"] == "ok"
    assert "GPU cluster incident assistant" in c.get("/").text


def test_incident_list_and_unknown():
    assert len(c.get("/api/incidents").json()) == 7
    assert c.post("/api/incidents/bogus-0/analyze").status_code == 404
    assert c.post("/api/incidents/xid79-x/analyze").status_code == 404


def test_apply_before_approve_is_409_then_flow_audited():
    a = c.post("/api/incidents/xid79-0/analyze", headers=S).json()
    first = a["actions"][0]["id"]
    assert c.post(f"/api/actions/{first}/apply", headers=S).status_code == 409
    assert c.post(f"/api/actions/{first}/approve", json={"approver": "sam"}, headers=S).json()["state"] == "approved"
    assert c.post(f"/api/actions/{first}/apply", headers=S).json()["state"] == "applied (simulated)"
    events = [e["event"] for e in c.get("/api/audit", headers=S).json() if e["action"] == first]
    assert events == ["proposed", "approved", "applied"]


def test_blocked_action_refused_over_http():
    a = c.post("/api/incidents/ib_flap-0/analyze", headers=S).json()
    blocked = next(x for x in a["actions"] if x["radius"]["blocked"])
    r = c.post(f"/api/actions/{blocked['id']}/approve", json={"approver": "sam"}, headers=S)
    assert r.status_code == 409 and "change window" in r.json()["detail"]


def test_sessions_are_isolated():
    c.post("/api/incidents/env-0/analyze", headers={"x-session": "a"})
    aid = c.post("/api/incidents/env-0/analyze", headers={"x-session": "a"}).json()["actions"][0]["id"]
    c.post(f"/api/actions/{aid}/approve", json={"approver": "x"}, headers={"x-session": "a"})
    b = c.post("/api/incidents/env-0/analyze", headers={"x-session": "b"}).json()
    assert b["actions"][0]["state"] == "proposed"


def test_healthy_has_no_actions_or_ticket():
    a = c.post("/api/incidents/healthy-0/analyze", headers=S).json()
    assert a["actions"] == [] and a["vendor_ticket"] is None and a["verdict"]["fault_found"] is False


def test_eval_endpoint_matches_offline_run():
    r = c.get("/api/eval").json()
    assert r["passed"] and r["cases"] == 70


def test_eval_floor_is_enforced(monkeypatch):
    monkeypatch.setattr(evaluate, "analyse", lambda inc: {"findings": [], "busbw": {"deficit_pct": 0}})
    assert evaluate.run()["passed"] is False


def test_eval_scores_every_kind_over_all_seeds():
    r = evaluate.run()
    assert r["passed"] and all(v >= evaluate.FLOOR for v in r["overall"].values())

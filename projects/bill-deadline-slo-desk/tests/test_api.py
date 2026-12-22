from fastapi.testclient import TestClient

from billdesk.api import app

client = TestClient(app)
POSTMORTEM = {
    "cause": "Expired certificate", "action": "Alert 30 days ahead", "owner": "Kofi", "due": "2030-03-26",
}


def post(path, body=None):
    return client.post(path, json=body or {})


def test_incident_flow_releases_bills_and_requires_a_postmortem():
    start = post("/api/reset").json()
    assert start["risk"]["bills"] == 7
    assert next(s for s in start["stages"] if s["key"] == "pay")["alert"] == "page"

    assert post("/api/incidents/INC-31/runbook").status_code == 409
    post("/api/incidents/INC-31/command", {"who": "Dana"})
    assert post("/api/incidents/INC-31/resolve", POSTMORTEM).status_code == 409
    after = post("/api/incidents/INC-31/runbook").json()
    assert after["risk"]["bills"] == 0

    missing = post("/api/incidents/INC-31/resolve", {**POSTMORTEM, "owner": ""})
    assert missing.status_code == 409 and "owner" in missing.json()["detail"]
    done = post("/api/incidents/INC-31/resolve", POSTMORTEM).json()
    assert done["incidents"][0]["resolved"]


def test_on_call_handover_refuses_a_tired_engineer():
    post("/api/reset")
    state = post("/api/on-call", {"who": "Dana"}).json()
    assert [t["name"] for t in state["team"] if t["tonight"]] == ["Dana"]
    assert post("/api/on-call", {"who": "Priya"}).status_code == 409


def test_health_metrics_and_unknown_incident():
    assert client.get("/health").status_code == 200
    assert 'bill_stage_total{stage="pay"}' in client.get("/metrics").text
    assert post("/api/incidents/INC-99/runbook").status_code == 404

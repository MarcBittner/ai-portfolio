import pytest
from fastapi.testclient import TestClient

from pas_engine.api import app

c = TestClient(app)


@pytest.fixture(autouse=True)
def _reset():
    c.post("/api/reset")
    yield


def test_health_and_page():
    h = c.get("/health").json()
    assert h["ok"] and h["version"] == "0.1.0"
    assert "fhir-pas-service-engine" in c.get("/").text


def test_samples_shape():
    s = c.get("/api/samples").json()
    assert set(s["responses"]) == {"approved", "denied", "pended"}
    assert s["requests"]["invalid"]["request"]["patient"].get("member_id") is None
    assert s["crosswalk"]


def test_adaptor_ingest_approve_and_invalid():
    ok = c.post("/api/adaptor/ingest", json={"scenario": "approve"}).json()
    assert ok["accepted"] and ok["bundle"]["resourceType"] == "Bundle"
    assert all(x["pass"] for x in ok["checks"])
    bad = c.post("/api/adaptor/ingest", json={"scenario": "invalid"}).json()
    assert not bad["accepted"]
    assert bad["dead_letter"]["topic"] == "pas.request.dlq"
    bus = c.get("/api/bus").json()
    assert bus["stats"]["outbound"] == 1
    assert bus["stats"]["dead_lettered"] == 1


def test_response_decision_and_letter_paths():
    r = c.post("/api/adaptor/response", json={"scenario": "denied"}).json()
    assert r["ok"] and r["decision"]["status"] == "denied"
    letter = c.post("/api/engine/letter", json={"scenario": "denied"}).json()
    assert "DECISION: DENIED" in letter["letter"]["body"]
    assert letter["path"] == "template-unavailable"
    assert letter["spans"]
    slow = c.post("/api/engine/letter", json={"scenario": "approved", "simulate_timeout": True}).json()
    assert slow["path"] == "template-deadline"
    assert slow["deadline_ms"] == 1200
    assert slow["latency_ms"] < 1200


def test_triage_queue_endpoints():
    q = c.post("/api/engine/triage", json={"scenario": "approved"}).json()
    assert q["queued"] and q["queue_depth"] == 1 and q["mode"] == "async"
    d = c.post("/api/engine/triage/drain").json()
    assert d["queue_depth"] == 0 and len(d["processed"]) == 1
    assert d["processed"][0]["request_id"] == "PA-2026-000418"


def test_agent_lifecycle_endpoints():
    state = c.get("/api/agent/state").json()
    assert state["state"] == "draft"
    assert state["production"]["revision"] == 1
    assert not c.post("/api/agent/stage").json()["ok"]
    assert c.post("/api/agent/validate").json()["ok"]
    assert c.post("/api/agent/stage").json()["ok"]
    promoted = c.post("/api/agent/promote").json()
    assert promoted["ok"] and promoted["revision"] == 2
    req = c.post("/api/agent/request", json={"scenario": "approved"}).json()
    assert req["ok"] and req["revision"] == 2 and req["version"] == "1.1.0"
    assert "APPROVED" in req["letter"]["body"]
    rb = c.post("/api/agent/rollback").json()
    assert rb["ok"] and rb["active"]["revision"] == 1
    assert not c.post("/api/agent/rollback").json()["ok"]


def test_broken_config_is_refused():
    assert c.post("/api/agent/broken").status_code == 200
    v = c.post("/api/agent/validate").json()
    assert not v["ok"] and v["state"] == "draft"
    failed = [x["name"] for x in v["validation"]["checks"] if not x["pass"]]
    assert any("prompt.system" in name for name in failed)
    assert not c.post("/api/agent/stage").json()["ok"]


def test_metrics_endpoint_counts_letter_requests():
    c.post("/api/engine/letter", json={"scenario": "approved"})
    c.post("/api/engine/letter", json={"scenario": "approved", "simulate_timeout": True})
    m = c.get("/api/metrics").json()
    assert m["requests"] == 2
    assert m["deterministic_answers"] == 2
    assert m["template_rate"] == 1.0
    assert c.post("/api/reset").json()["ok"]
    assert c.get("/api/metrics").json()["requests"] == 0

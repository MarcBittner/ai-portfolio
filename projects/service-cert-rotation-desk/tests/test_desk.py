import pytest
from fastapi.testclient import TestClient

from certdesk import diagnose, estate, evaluate, llm, rotate, scan
from certdesk.api import app


@pytest.fixture
def world():
    return estate.build()


def test_planted_problems_are_all_found():
    assert evaluate.run()["ok"]


def test_worst_first_and_healthy_service_clean(world):
    rows = scan.inventory(world)
    assert rows[0]["service"] == "entity-graph"
    assert next(r for r in rows if r["service"] == "sandbox-detonator")["findings"] == []


def test_real_handshake_reports_expired_and_revoked(world):
    assert "expired" in rotate.probe(world, world.services["entity-graph"])["detail"]
    assert "revoked" in rotate.probe(world, world.services["analyst-notes"])["detail"]
    assert rotate.probe(world, world.services["search-api"])["ok"]


def test_rotation_stops_until_trust_bundle_is_published(world):
    before = world.services["entity-graph"].cert.serial_number
    first = rotate.rotate(world, "entity-graph", "sam")
    assert not first["applied"]
    assert world.services["entity-graph"].cert.serial_number == before
    rotate.publish_trust(world)
    second = rotate.rotate(world, "entity-graph", "sam")
    assert second["applied"] and second["steps"][-1]["ok"]
    assert before in world.old.revoked
    assert scan.findings(world.services["entity-graph"]) == []


def test_rotation_needs_an_approver(world):
    with pytest.raises(rotate.Refused):
        rotate.rotate(world, "entity-graph", "  ")


def test_diff_moves_issuer_and_applies_data_class_lifetime(world):
    text = rotate.diff(world, world.services["report-export"])
    assert "+  duration: 720h" in text and "+    name: mesh-2026" in text


def test_model_claim_without_evidence_is_rejected(world, monkeypatch):
    monkeypatch.setattr(llm, "ask", lambda *a: {"data": {"cause": "expired", "why": "log says so"}, "tier": "t", "label": "t"})
    out = diagnose.diagnose(world, diagnose.LOGS["misleading"])
    assert out["proposed_by"] == "model" and not out["accepted"] and out["cause"] == "not_certificate"


def test_unknown_model_cause_falls_back_to_rules(world, monkeypatch):
    monkeypatch.setattr(llm, "ask", lambda *a: {"data": {"cause": "reboot it"}, "tier": "t", "label": "t"})
    out = diagnose.diagnose(world, diagnose.LOGS["revoked"])
    assert out["proposed_by"] == "log-text rules" and out["cause"] == "revoked" and out["accepted"]


def test_api_flow(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    c = TestClient(app)
    assert c.get("/health").json() == {"ok": True}
    assert "rotation desk" in c.get("/").text
    h = {"x-session": "t1"}
    assert len(c.get("/api/state", headers=h).json()["services"]) == 12
    assert c.post("/api/rotate/entity-graph", json={"approved_by": ""}, headers=h).status_code == 409
    assert c.post("/api/rotate/nope", json={"approved_by": "a"}, headers=h).status_code == 404
    c.post("/api/trust", json={}, headers=h)
    assert c.post("/api/rotate/entity-graph", json={"approved_by": "a"}, headers=h).json()["applied"]
    assert c.post("/api/diagnose", json={"line": diagnose.LOGS["hostname"]}, headers=h).json()["cause"] == "hostname_mismatch"

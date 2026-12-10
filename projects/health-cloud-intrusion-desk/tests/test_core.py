from fastapi.testclient import TestClient

from intrusiondesk import engine, note
from intrusiondesk.api import app
from intrusiondesk.detections import run_tests
from intrusiondesk.world import ATTACK

client = TestClient(app)


def test_every_detection_passes_its_own_cases():
    assert all(t["passed"] == t["total"] for t in run_tests())


def test_alerts_only_on_attack_events():
    assert {a["event"] for a in engine.alerts()} <= ATTACK
    assert len(engine.alerts()) == 5


def test_alerts_join_into_one_patient_data_incident():
    inc = engine.incident()
    assert inc["severity"] == "SEV1"
    assert inc["identities"] == ["sam.ortiz", "svc-reporting"]
    assert inc["surfaces"] == ["cloudtrail", "edr", "network"]
    assert {e["id"] for e in inc["timeline"]} == ATTACK


def test_without_guardrails_patient_data_leaves():
    assert engine.replay(set())["patient_data_leaves"]


def test_each_guardrail_alone_stops_the_leak_without_blocking_normal_work():
    for g in engine.GUARDRAILS:
        r = engine.replay({g})
        assert not r["patient_data_leaves"], g
        assert r["normal_work_blocked"] == [], g


def test_earliest_guardrail_wins():
    r = engine.replay(set(engine.GUARDRAILS))
    assert (r["stopped_at"], r["blocked_by"]) == ("E05", "managed-device")


def test_wrong_draft_is_rejected():
    r = note.draft(engine.incident(), simulate_bad=True)
    assert len(r["rejected"]["reasons"]) == 3
    assert note.check(r["text"], engine.incident()) == []


def test_draft_that_drops_the_patient_data_is_rejected():
    assert note.check("A sign-on came from a new network [E05].", engine.incident()) == ["leaves out that patient data was shared"]


def test_no_gateway_falls_back_to_rules(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert note.draft(engine.incident())["written_by"].startswith("rules")


def test_containment_needs_the_commander():
    assert client.post("/api/contain", json={"action": "disable-key"}).status_code == 403
    assert client.post("/api/contain", json={"action": "disable-key", "approver": "incident-commander"}).status_code == 200


def test_pages():
    assert client.get("/health").json() == {"ok": True}
    assert "therapy marketplace" in client.get("/").text
    assert client.get("/api/state").json()["incident"]["alerts"] == 5

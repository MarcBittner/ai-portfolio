import pytest
from fastapi.testclient import TestClient

from huntverify import agent, api, hunts, verify

client = TestClient(api.app)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


@pytest.mark.parametrize("hunt", list(hunts.HUNTS))
def test_reference_query_verifies(hunt):
    result = verify.verify(hunt, hunts.HUNTS[hunt]["sql"])
    assert result["passed"], result["checks"]


def test_eval_gate_passes_and_every_bad_query_is_refused_for_its_reason():
    report = verify.evaluate()
    assert report["gate"] == "pass", report


def test_telemetry_survives_a_refused_write():
    verify.run("DELETE FROM file_events", verify.TRAIN_SEED)
    rows, err = verify.run("SELECT event_id FROM file_events", verify.TRAIN_SEED)
    assert rows and not err


def test_grounding_ignores_wildcards_and_flags_inventions():
    intel = hunts.HUNTS["c2"]["intel"]
    assert verify.ungrounded("SELECT 1 WHERE d LIKE '%cdn-sync-metrics.example%'", intel) == []
    assert verify.ungrounded("SELECT 1 WHERE d = '198.18.0.9'", intel) == ["198.18.0.9"]


def test_coverage_goes_blind_without_its_source():
    by_hunt = {h["hunt"]: h["recall"] for h in verify.coverage("network_events")}
    assert by_hunt["c2"] == 0 and by_hunt["persistence"] == 1


def test_alert_needs_verification_then_approval():
    h = {"x-session": "t1"}
    rid = client.post("/api/verify", json={"hunt": "c2", "sql": hunts.HUNTS["c2"]["sql"]}, headers=h).json()["rule"]
    assert client.post(f"/api/alerts/{rid}", headers=h).status_code == 409
    assert client.post("/api/approve", json={"rule": rid, "approver": "analyst"}, headers=h).status_code == 200
    found = client.post(f"/api/alerts/{rid}", headers=h).json()["alerts"]
    assert len(found) == 3
    case = client.post("/api/note", json={"rule": rid, "event_id": found[0]["event_id"]}, headers=h).json()
    assert {"firewall", "EDR process", "osquery launchd"} <= {e["source"] for e in case["timeline"]}
    assert client.post(f"/api/alerts/{rid}", headers={"x-session": "other"}).status_code == 404


def test_failed_query_cannot_be_approved():
    rid = client.post("/api/verify", json={"hunt": "c2", "sql": "SELECT event_id FROM answer_key"}).json()["rule"]
    assert client.post("/api/approve", json={"rule": rid, "approver": "analyst"}).status_code == 409


def test_model_output_is_cleaned_and_checked():
    assert agent.extract_sql("Sure:\n```sql\nSELECT event_id FROM file_events;\n```") == "SELECT event_id FROM file_events"
    assert agent.invented_values("Seen on mac-99 at 10:00", "host mac-07 at 10:00") == ["mac-99"]
    assert agent.draft("c2")["source"] == "reference"

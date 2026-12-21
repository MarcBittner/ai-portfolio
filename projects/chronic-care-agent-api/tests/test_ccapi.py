import pytest
from ccapi import agent, llm, rules, state
from ccapi.api import app
from ccapi.fhir_source import OBSERVATIONS, ThirdPartyFhir, TransientError
from ccapi.sync import parse_observation, sync_patient, with_retries
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    state.reset()


client = TestClient(app)


def test_retry_recovers_from_two_upstream_failures():
    res = sync_patient(ThirdPartyFhir(fail_first=2), "pt-102")
    assert res["attempts"] == 3 and len(res["retry_log"]) == 2


def test_retry_gives_up_and_api_reports_502():
    state.SOURCE.fail_first = 9
    assert client.post("/api/patients/pt-102/sync").status_code == 502
    state.SOURCE.fail_first = 2


def test_with_retries_raises_after_last_attempt():
    def boom() -> int:
        raise TransientError("x")

    with pytest.raises(TransientError):
        with_retries(boom, attempts=2)


def test_bad_observations_are_quarantined_not_loaded():
    body = client.post("/api/patients/pt-103/sync").json()
    reasons = {q["resource_id"]: q["reasons"] for q in body["quarantined"]}
    assert "o9" in reasons and "plausible range" in reasons["o9"][0]
    assert "o10" in reasons and "unit" in reasons["o10"][0]
    assert all(r["value"] != 5000 for r in body["readings"])


def test_unsupported_code_is_quarantined():
    res = dict(OBSERVATIONS["pt-101"][0])
    res["code"] = {"coding": [{"code": "0000-0"}]}
    assert parse_observation(res).reasons == ["unsupported code 0000-0"]


def test_hypoglycemia_is_urgent_and_routine_hba1c_is_not():
    body = client.post("/api/patients/pt-102/sync").json()
    sev = {f["code"]: f["severity"] for f in body["flags"]}
    assert sev == {"hypoglycemia": "urgent", "hba1c_off_target": "routine"}


def test_steady_patient_has_no_flags():
    assert client.post("/api/patients/pt-101/sync").json()["flags"] == []


def test_draft_needs_sync_first():
    assert client.post("/api/patients/pt-101/draft").status_code == 409


def test_without_model_draft_is_template_and_says_so():
    client.post("/api/patients/pt-102/sync")
    rev = client.post("/api/patients/pt-102/draft").json()
    assert rev["draft"]["source"] == "template" and rev["urgent"] and rev["draft"]["problems"]


@pytest.mark.parametrize("text", ["Please double your dose tonight.", "Take 10 units of insulin now.", "Your reading was 999."])
def test_safety_check_rejects_unsafe_model_text(text):
    assert agent.check(text, rules.evaluate([]))


def test_reassurance_is_rejected_when_readings_are_flagged():
    flags = rules.evaluate(state.READINGS.get("x", []) or [])
    assert not agent.check("Your glucose is in range.", flags)
    client.post("/api/patients/pt-102/sync")
    flagged = rules.evaluate(state.READINGS["pt-102"])
    assert any("reassures" in p for p in agent.check("Your glucose levels are within normal range.", flagged))


def test_model_draft_with_dosing_falls_back_to_template(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a: {"text": "Skip your next dose.", "label": "m", "tier": "free", "error": None})
    client.post("/api/patients/pt-102/sync")
    d = client.post("/api/patients/pt-102/draft").json()["draft"]
    assert d["source"] == "template" and "dosing" in d["problems"][0]


def test_good_model_draft_is_kept(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a: {"text": "Hi Priya, a clinician has reviewed your readings and will call you.",
                                                "label": "m", "tier": "free", "error": None})
    client.post("/api/patients/pt-102/sync")
    d = client.post("/api/patients/pt-102/draft").json()["draft"]
    assert d["source"] == "model" and d["label"] == "m"


def test_review_decision_flow_and_audit():
    client.post("/api/patients/pt-102/sync")
    rid = client.post("/api/patients/pt-102/draft").json()["id"]
    ok = client.post(f"/api/reviews/{rid}/decision", json={"action": "approve", "reviewer": "Dr. Lee"})
    assert ok.json()["status"] == "approved" and ok.json()["final_text"]
    assert client.post(f"/api/reviews/{rid}/decision", json={"action": "reject", "reviewer": "Dr. Lee"}).status_code == 409
    assert any(e["event"] == "decision" and e["reviewer"] == "Dr. Lee" for e in client.get("/api/events").json())


def test_edit_is_safety_checked():
    client.post("/api/patients/pt-102/sync")
    rid = client.post("/api/patients/pt-102/draft").json()["id"]
    bad = client.post(f"/api/reviews/{rid}/decision", json={"action": "edit", "reviewer": "Dr. Lee", "text": "Skip dinner insulin."})
    assert bad.status_code == 422


def test_request_id_and_metrics():
    r = client.get("/api/patients", headers={"x-request-id": "abc123"})
    assert r.headers["x-request-id"] == "abc123"
    assert 'http_requests_total{path="/api/patients",status="200"} 1' in client.get("/metrics").text

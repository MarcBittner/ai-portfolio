import json

from fastapi.testclient import TestClient

from automate import builder, engine, evals, llm
from automate.api import app

client = TestClient(app)
NO_SHOW = "When a client misses a therapy session, text them to reschedule, create a task for the front desk and tag them no-show"


def test_sample_request_becomes_rule():
    out = builder.draft(NO_SHOW, use_model=False)
    assert out["rule"] == {
        "trigger": "appointment.no_show",
        "conditions": [{"field": "visit_type", "op": "is", "value": "therapy"}],
        "actions": [{"type": "send_sms", "template": "reschedule"}, {"type": "create_task", "assignee": "front-desk"},
                    {"type": "add_tag", "tag": "no-show"}],
    }


def test_other_page_examples():
    pay = builder.draft("When a payment fails, email the client a payment link, retry the charge and create a task for billing",
                        use_model=False)["rule"]
    assert [a["type"] for a in pay["actions"]] == ["send_email", "retry_charge", "create_task"]
    phq = builder.draft("When a client submits a PHQ-9 with a score of at least 15, create a task for the clinician and draft a chart note",
                        use_model=False)["rule"]
    assert phq["conditions"] == [{"field": "form", "op": "is", "value": "phq9"}, {"field": "score", "op": "at_least", "value": 15}]
    assert [a["type"] for a in phq["actions"]] == ["create_task", "draft_chart_note"]


def test_bad_model_draft_is_rejected(monkeypatch):
    bad = {"trigger": "payment.failed", "actions": [{"type": "send_to_collections"}]}
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply(json.dumps(bad), "free", "model"))
    out = builder.draft(NO_SHOW)
    assert out["rule"]["trigger"] == "appointment.no_show"
    assert "rejected" in out["source"] and out["notes"]


def test_wrong_trigger_from_model_is_rejected(monkeypatch):
    wrong = {"trigger": "appointment.booked", "actions": [{"type": "send_sms", "template": "welcome"}]}
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply(json.dumps(wrong), "free", "model"))
    assert builder.draft(NO_SHOW)["rule"]["trigger"] == "appointment.no_show"


def test_all_checks_pass():
    report = evals.run()
    assert [r for r in report["rows"] if not r["passed"]] == []


def test_condition_must_match():
    eng = engine.Engine(builder.draft(NO_SHOW, use_model=False)["rule"])
    event = {"id": "e", "type": "appointment.no_show", "client": "x", "data": {"visit_type": "nutrition"}}
    assert eng.deliver(event) is None


def test_api_outage_then_retry():
    assert client.get("/health").status_code == 200
    rule = client.post("/api/draft", json={"text": NO_SHOW, "use_model": False}).json()["rule"]
    run = client.post("/api/run", json={"rule": rule, "scenario": "outage"}).json()
    assert run["status"] == "needs_attention" and run["sent"] == 0
    again = client.post("/api/retry", json={"session": run["session"], "run": run["id"]}).json()
    assert again["status"] == "completed" and again["sent"] == 3
    assert client.post("/api/retry", json={"session": run["session"], "run": run["id"]}).status_code == 409


def test_api_rejects_invalid_rule():
    assert client.post("/api/run", json={"rule": {"trigger": "x"}}).status_code == 422
    assert "Practice waitlist automation" in client.get("/").text


CANCEL = "When a patient cancels a cleaning visit, offer the slot to the waitlist, text them to reschedule and create a task for the front desk"


def test_cancellation_offers_slot_to_waitlist():
    rule = builder.draft(CANCEL, use_model=False)["rule"]
    assert rule["trigger"] == "appointment.cancelled"
    assert rule["conditions"] == [{"field": "visit_type", "op": "is", "value": "cleaning"}]
    assert [a["type"] for a in rule["actions"]] == ["offer_waitlist", "send_sms", "create_task"]
    run = client.post("/api/run", json={"rule": rule, "scenario": "duplicate"}).json()
    assert run["status"] == "completed" and run["sent"] == 3 and run["runs"] == 1

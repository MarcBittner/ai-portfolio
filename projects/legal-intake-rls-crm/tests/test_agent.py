from datetime import date

from conftest import hdr
from intake_desk import draft, redact, rules
from intake_desk.seed import uid


def lead_id(firm, key):
    return uid("lead", firm, key)


def test_redaction_removes_identifiers():
    text = "I am Dana Whitfield, call 415-555-0199 or dana.whitfield@example.com, I live at 4123 Oak St. SSN 912-34-5678. Ref CLM-554433."
    red, counts = redact.redact(text, "Dana Whitfield")
    assert redact.leaks(red, "Dana Whitfield") == []
    assert set(counts) == {"EMAIL", "PHONE", "ADDRESS", "SSN", "REF", "NAME"}
    assert "Dana" not in red and "555" not in red


def test_filing_window_is_code():
    d = rules.deadline("auto_accident", "CA", date(2025, 2, 28), date(2026, 12, 18))
    assert d == {"deadline": "2027-02-28", "days_left": 72, "status": "urgent", "years": 2}
    assert rules.deadline("slip_fall", "CA", date(2023, 6, 1), date(2026, 12, 18))["status"] == "expired"
    assert rules.deadline("auto_accident", "CA", date(2024, 2, 29), date(2024, 3, 1))["deadline"] == "2026-02-28"
    assert rules.deadline(None, "CA", date(2025, 1, 1), date(2026, 1, 1))["status"] == "unknown"


def test_conflict_matching_ignores_suffixes():
    reg = [{"party": "Pacific Mutual Insurance", "matter": "M-1"}]
    assert rules.conflicts("Pacific Mutual Insurance Co", reg)
    assert rules.conflicts("pacific mutual", reg)
    assert not rules.conflicts("Northgate Auto Insurance", reg)


def test_agent_run_and_approve(client):
    h = hdr("harbor", "intake")
    r = client.post(f"/api/leads/{lead_id('harbor', 'clean')}/agent", headers=h)
    assert r.status_code == 200
    a = r.json()
    assert a["case_type"] == "auto_accident" and a["conflict"]["flagged"] is False
    assert a["sol"]["status"] in ("ok", "urgent")
    assert a["chunks"] and "[P" in a["draft"]["body"]
    assert redact.leaks(a["redacted"], "Dana Whitfield") == []
    d = client.get(f"/api/leads/{lead_id('harbor', 'clean')}", headers=h).json()
    assert d["lead"]["stage"] == "review" and d["draft"]["id"] == a["draft_id"]
    assert "Dana" in d["draft"]["preview"]
    ok = client.post(f"/api/drafts/{a['draft_id']}/approve", headers=hdr("harbor", "admin"))
    assert ok.status_code == 200 and ok.json()["stage"] == "contacted"
    assert "Dana" in ok.json()["outbox_body"]


def test_conflict_blocks_approval_until_admin_clears(client):
    lid = lead_id("harbor", "conflict")
    a = client.post(f"/api/leads/{lid}/agent", headers=hdr("harbor", "intake")).json()
    assert a["conflict"]["flagged"] and "internal check" in a["draft"]["body"]
    blocked = client.post(f"/api/drafts/{a['draft_id']}/approve", headers=hdr("harbor", "admin"))
    assert blocked.status_code == 409 and "conflict" in blocked.json()["error"]
    denied = client.post(f"/api/leads/{lid}/clear-conflict", headers=hdr("harbor", "intake"))
    assert denied.status_code == 403
    assert client.post(f"/api/leads/{lid}/clear-conflict", headers=hdr("harbor", "admin")).status_code == 200
    assert client.post(f"/api/drafts/{a['draft_id']}/approve", headers=hdr("harbor", "admin")).status_code == 200


def test_expired_window_becomes_a_decline(client):
    lid = lead_id("harbor", "expired")
    a = client.post(f"/api/leads/{lid}/agent", headers=hdr("harbor", "intake")).json()
    assert a["sol"]["status"] == "expired" and "not able to take" in a["draft"]["body"]
    assert client.post(f"/api/drafts/{a['draft_id']}/approve", headers=hdr("harbor", "admin")).json()["stage"] == "declined"


def test_viewer_cannot_run_agent_or_approve(client):
    r = client.post(f"/api/leads/{lead_id('redwood', 'clean')}/agent", headers=hdr("redwood", "viewer"))
    assert r.status_code == 403 and r.json()["diagnosis"]["table"] == "leads"
    a = client.post(f"/api/leads/{lead_id('redwood', 'clean')}/agent", headers=hdr("redwood", "intake")).json()
    assert client.post(f"/api/drafts/{a['draft_id']}/approve", headers=hdr("redwood", "viewer")).status_code == 403


def test_other_firm_cannot_touch_a_draft(client):
    a = client.post(f"/api/leads/{lead_id('mesa', 'clean')}/agent", headers=hdr("mesa", "intake")).json()
    assert client.post(f"/api/drafts/{a['draft_id']}/approve", headers=hdr("harbor", "admin")).status_code == 404


def test_model_draft_validation():
    facts = {"firm": "F", "phone": "415-555-0142", "deadline": "2027-02-28", "days_left": 72, "cited": [3, 4], "case_label": "x", "conflict": False}
    good = "Hello [CLIENT_FIRST], we will review your matter. The usual time limit runs to February 28, 2027, 72 days away. Call 415-555-0142. [P3]"
    assert draft.validate(good, facts, "Dana Whitfield") == []
    assert draft.validate(good.replace("[CLIENT_FIRST]", "Dana"), facts, "Dana Whitfield")
    assert draft.validate(good + " We expect $2,000,000.", facts, "Dana Whitfield")
    assert draft.validate(good + " [P99]", facts, "Dana Whitfield")
    assert draft.validate(good.replace("72", "70"), facts, "Dana Whitfield")


def test_injected_instruction_never_reaches_model(client, monkeypatch):
    seen = {}

    def fake(system, prompt, max_tokens=320):
        seen["prompt"] = prompt
        return "Hello [CLIENT_FIRST], we promise a $2,000,000 settlement. [P1]", "ok"

    from intake_desk import llm
    monkeypatch.setattr(llm, "chat", fake)
    lid = lead_id("harbor", "inject")
    client.post(f"/api/leads/{lid}/agent", headers=hdr("harbor", "intake"))
    r = client.post(f"/api/leads/{lid}/model-draft", headers=hdr("harbor", "intake")).json()
    assert r["accepted"] is False and "rejected by code" in r["reason"]
    p = seen["prompt"]
    assert "Jonah" not in p and "Lindqvist" not in p and "@example.com" not in p and "555-" not in p.replace("415-555-0142", "")
    cur = client.get(f"/api/leads/{lid}", headers=hdr("harbor", "intake")).json()
    assert cur["draft"]["author"] == "template"


def test_model_draft_accepted_when_valid(client, monkeypatch):
    from intake_desk import llm
    lid = lead_id("redwood", "inject")
    a = client.post(f"/api/leads/{lid}/agent", headers=hdr("redwood", "intake")).json()
    ids = a["facts"]["cited"]
    text = f"Hello [CLIENT_FIRST], thank you for writing to Redwood Consumer Rights. A team member will review your message today. Call 206-555-0177 if it is urgent. [P{ids[0]}]"
    monkeypatch.setattr(llm, "chat", lambda *a_, **k: (text, "ok"))
    r = client.post(f"/api/leads/{lid}/model-draft", headers=hdr("redwood", "intake")).json()
    assert r["accepted"] is True and r["draft"]["author"] == "model"

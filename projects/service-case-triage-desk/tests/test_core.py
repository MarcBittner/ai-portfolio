import json

import pytest

from casedesk import ai, oauth, rules
from casedesk.data import SAMPLES
from casedesk.desk import Desk, DeskError
from casedesk.evaluate import evaluate


def test_validation_rules_reported_like_salesforce():
    errs = rules.validate({"subject": "x", "description": "short", "contact_email": "nope", "origin": "Fax",
                           "priority": "Urgent"})
    assert [e["message"][:3] for e in errs] == ["VR1", "VR2", "VR3", "VR4", "VR5"]
    assert all(e["fields"] for e in errs)


def test_valid_sample_passes():
    assert rules.validate(SAMPLES["billing"]) == []


def test_routing_first_match_wins_and_default():
    assert rules.route({"priority": "Urgent", "category": "billing_question"})["queue"] == "Escalations"
    assert rules.route({"priority": "Medium", "category": "billing_question"})["queue"] == "Billing Desk"
    assert rules.route({"priority": "Low", "category": "other"})["queue"] == "Triage"


def test_redaction_masks_before_model():
    t, c = rules.redact("mail a@b.test call 312-555-0148 ssn 123-45-6789 card 4111 1111 1111 1111")
    assert "a@b.test" not in t and "0148" not in t and "6789" not in t and "4111" not in t
    assert c == {"EMAIL": 1, "SSN": 1, "CARD": 1, "PHONE": 1}


def test_token_scopes_expiry_and_tamper():
    t = oauth.issue("reporting-bi", "demo-reporting-secret")
    h = "Bearer " + t["access_token"]
    assert oauth.check(h, "case:read")[0] == 200
    assert oauth.check(h, "case:create")[0] == 403
    assert oauth.check(h + "x", "case:read")[0] == 401
    assert oauth.check(h, "case:read", now=10**12)[0] == 401
    assert oauth.issue("reporting-bi", "wrong") is None


def test_triage_never_auto_applies_and_flags_injection():
    s = SAMPLES["injection"]
    t = ai.triage(s["subject"], s["description"], use_model=False)
    assert t["auto_apply"] is False and "text addressed to the AI was ignored" in t["review_reasons"]
    assert t["category"] == "matter_status"


@pytest.mark.parametrize("sim", ["timeout", "garbage"])
def test_model_failure_falls_back_with_clear_error(sim):
    s = SAMPLES["billing"]
    t = ai.triage(s["subject"], s["description"], use_model=True, simulate=sim)
    assert t["source"] == "rules" and "must review" in t["error"] and "model error" in t["review_reasons"]
    assert t["category"] == "billing_question"


def test_model_output_validated_against_picklists(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(ai.llm, "chat", lambda *a, **k: {
        "text": '{"category": "refund_bot", "priority": "Low", "reply": "hi"}', "tier": "t", "label": "l"})
    s = SAMPLES["billing"]
    assert ai.triage(s["subject"], s["description"])["source"] == "rules"
    monkeypatch.setattr(ai.llm, "chat", lambda *a, **k: {
        "text": '{"category": "billing_question", "priority": "Low", "reply": "We will refund."}', "tier": "t", "label": "l"})
    t = ai.triage(s["subject"], s["description"])
    assert t["source"] == "model, validated" and t["priority"] == "Low"


def test_prompt_text_is_redacted(monkeypatch):
    seen = {}
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(ai.llm, "chat", lambda sys, prompt, **k: seen.update(p=prompt) or {"text": "", "tier": "offline", "label": ""})
    s = SAMPLES["complaint"]
    ai.triage(s["subject"], s["description"])
    assert "4111" not in seen["p"] and "[CARD]" in seen["p"]


def test_review_applies_routing_and_enforces_matter_number():
    d = Desk()
    c = d.create(SAMPLES["billing"], "portal", use_model=False)
    assert c["queue"] == "Triage" and not c["applied"]
    r = d.review(c["id"], "accept", None, None, "agent")
    assert r["queue"] == "Billing Desk" and r["status"] == "Open"
    with pytest.raises(DeskError) as e:
        d.review(c["id"], "accept", None, None, "agent")
    assert e.value.status == 409
    c2 = d.create({**SAMPLES["billing"], "subject": "Another invoice problem"}, "portal", use_model=False)
    with pytest.raises(DeskError) as e:
        d.review(c2["id"], "override", "complaint", "Urgent", "agent")
    assert "VR5" in e.value.msg


def test_create_rejects_invalid_and_audits():
    d = Desk()
    with pytest.raises(DeskError) as e:
        d.create({"subject": "x"}, "portal")
    assert e.value.status == 400 and json.loads(e.value.msg)[0]["fields"] == ["subject"]
    assert d.audit[0]["action"] == "rejected"


def test_audit_chain_links():
    d = Desk()
    c = d.create(SAMPLES["billing"], "portal", use_model=False)
    d.review(c["id"], "accept", None, None, "agent")
    assert len(d.audit) == 2 and d.audit[0]["hash"] != d.audit[1]["hash"]


def test_eval_gate():
    r = evaluate()
    assert r["category_accuracy"] >= 0.9 and r["priority_accuracy"] >= 0.9

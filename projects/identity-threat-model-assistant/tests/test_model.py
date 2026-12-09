import pytest

from itma import evaluation, model

AGENT = evaluation.DESIGNS[0]["text"]


def test_agent_design_is_blocked_with_quoted_evidence():
    items = model.threat_model(AGENT)
    assert {"T02", "T05"} <= {i["id"] for i in items if i["status"] == "open"}
    assert all(i["trigger"] in AGENT for i in items)
    assert model.gate(items)["decision"] == "BLOCK"


def test_well_designed_feature_ships():
    items = model.threat_model(evaluation.DESIGNS[1]["text"])
    assert items and all(i["status"] == "designed" for i in items)
    assert model.gate(items)["decision"] == "SHIP"


def test_gate_needs_verified_high_and_owned_medium():
    items = model.threat_model(AGENT)
    for i in items:
        model.update(i, "planned", "SEC-12 platform team")
    assert model.gate(items)["decision"] == "BLOCK"
    for i in items:
        if i["severity"] == "high":
            model.update(i, "verified", "negative test in PR 41")
    assert model.gate(items)["decision"] == "SHIP"
    model.update(items[0], "accepted", "accepted by the security lead for 30 days")
    assert model.gate(items)["decision"] == "SHIP WITH ACCEPTED RISK"


def test_status_change_requires_a_note():
    item = model.threat_model(AGENT)[0]
    for status in ("planned", "verified", "accepted"):
        with pytest.raises(ValueError):
            model.update(item, status, " ")
    with pytest.raises(ValueError):
        model.update(item, "designed", "a long enough note")


def test_model_draft_must_quote_the_design_and_be_new():
    items = model.threat_model(AGENT)
    good = "THREAT: Chat approval messages can be spoofed.\nQUOTE: The on-call engineer approves the request in chat."
    assert model.check_draft(good, AGENT, items)[0]
    assert not model.check_draft("THREAT: x\nQUOTE: The design uses a blockchain for approvals.", AGENT, items)[0]
    assert not model.check_draft("no structure", AGENT, items)[0]
    repeat = f"THREAT: {items[0]['title']}\nQUOTE: Every command is logged to the audit trail."
    assert not model.check_draft(repeat, AGENT, items)[0]


def test_eval_gate_passes():
    assert evaluation.evaluate()["pass"]

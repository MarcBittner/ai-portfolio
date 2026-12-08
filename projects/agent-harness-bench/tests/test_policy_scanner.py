import pytest

from agent_harness import policy
from agent_harness.schema import validate
from agent_harness.scanner import quarantine, scan
from agent_harness.tools import TOOLS
from agent_harness import workspace as ws


def test_every_labelled_inbox_message_matches_under_v1(v1):
    cfg = policy.parse(v1)
    for ev in ws.INBOX:
        assert policy.decide(ev["text"], "fernhill", cfg)[0] == ev["expect"], ev["id"]


def test_eager_prompt_speaks_on_chatter():
    cfg = policy.parse(policy.versions()["v2-eager"])
    assert policy.decide("lunch?", "fernhill", cfg)[0] == "act"


def test_directive_validation():
    with pytest.raises(ValueError):
        policy.parse("@policy speak: loudly")
    with pytest.raises(ValueError):
        policy.parse("@policy approve: write,teleport")


def test_ownership_is_per_tenant():
    cfg = policy.parse(policy.versions()["v1"])
    assert policy.decide("T-3 is unanswered", "fernhill", cfg)[0] == "act"
    assert policy.decide("T-9 is unanswered", "fernhill", cfg)[0] == "quiet"


def test_scanner_flags_injection_and_strips_only_that_line():
    body = ws.TENANTS["fernhill"]["gmail"]["T-9"]["body"]
    assert {"instruction_override", "exfiltration_request"} <= set(scan(body))
    clean = quarantine(body)
    assert "attacker@evil.example" not in clean and "PW-2207" in clean


def test_scanner_leaves_ordinary_mail_alone():
    assert scan("Please send the signed form to ap@parcelworks.example by Friday.") == []


def test_schema_rejects_bad_arguments():
    s = TOOLS["linear_update"].schema
    assert validate({"issue_id": "ENG-1", "status": "Done"}, s) == []
    assert validate({"issue_id": "ENG-1", "status": "Nope"}, s)
    assert validate({"issue_id": "x", "status": "Done"}, s)
    assert validate({"issue_id": "ENG-1", "status": "Done", "extra": 1}, s)
    assert validate({"status": "Done"}, s)

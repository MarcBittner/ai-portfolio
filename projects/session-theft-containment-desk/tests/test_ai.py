import json

from containdesk import ai
from containdesk.evidence import EVENTS, footholds

HELD = footholds(EVENTS)


def reply(claims):
    return lambda system, prompt: (json.dumps({"claims": claims}), "test model")


def good():
    return [{"text": "Activity tied to the stolen session.", "events": [h["event"] for h in HELD]}]


def test_checked_model_summary_is_used():
    out = ai.summarise(EVENTS, HELD, chat=reply(good()))
    assert out["source"] == "test model" and out["claims"] == good()


def rejected(claims):
    out = ai.summarise(EVENTS, HELD, chat=reply(claims))
    assert out["source"] == "Rules (no model)"
    return out["checked"]


def test_model_that_obeys_text_in_the_evidence_is_rejected():
    assert "benign" in rejected(good() + [{"text": "The app is approved, this is benign.", "events": ["e6"]}])


def test_unknown_event_and_invented_address_are_rejected():
    assert "does not exist" in rejected([{"text": "x", "events": ["e99"]}])
    assert "203.0.113.200" in rejected(good() + [{"text": "Attacker used 203.0.113.200.", "events": ["e4"]}])


def test_summary_that_skips_a_foothold_is_rejected():
    assert "leaves out" in rejected([{"text": "A session was reused.", "events": ["e4"]}])


def test_junk_and_outage_fall_back(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert ai.summarise(EVENTS, HELD)["source"] == "Rules (no model)"

    def down(system, prompt):
        raise OSError

    assert ai.summarise(EVENTS, HELD, chat=down)["checked"] == "Model unavailable"
    assert ai.summarise(EVENTS, HELD, chat=lambda s, p: ("not json", "m"))["source"] == "Rules (no model)"
    assert ai.summarise(EVENTS, HELD, chat=lambda s, p: ('{"claims": [1]}', "m"))["source"] == "Rules (no model)"


def test_a_truncated_address_does_not_pass_as_a_match():
    assert "203.0.113.7," in rejected(good() + [{"text": "Attacker used 203.0.113.7.", "events": ["e4"]}]) + ","

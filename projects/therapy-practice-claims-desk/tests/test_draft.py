import json

from practice_desk import draft, llm
from practice_desk.transcripts import ROSTERS, T


def test_model_sees_only_the_masked_text_and_never_a_code(monkeypatch):
    seen = {}

    def fake(system, prompt, max_tokens=420):
        seen["system"], seen["prompt"] = system, prompt
        return json.dumps({"data": "[CLIENT_1] described worry about [ORG_1].", "assessment": "Anxiety themes.", "plan": "Thought record daily."})

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    monkeypatch.setattr(llm, "chat", fake)
    res = draft.draft(T[1], ROSTERS[1], True)
    for ident in ("Maya", "Lindqvist", "Colleen", "Hartwell", "415-555-0142", "418 Alder"):
        assert ident not in seen["prompt"] and ident not in seen["system"]
    assert not any(code in seen["prompt"] + seen["system"] for code in ("90832", "90834", "90837", "90839"))
    assert res["source"] == "model" and "Maya Lindqvist described worry about Hartwell Logistics" in res["body"]


def test_leaky_model_output_is_rejected_and_the_rules_write_the_note(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: json.dumps({"data": "Maya is anxious.", "assessment": "a", "plan": "p"}))
    res = draft.draft(T[1], ROSTERS[1], True)
    assert res["source"] == "rules" and "rejected" in res["why"]


def test_no_model_answer_falls_back_to_rules(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: None)
    assert draft.draft(T[2], ROSTERS[2], True)["source"] == "rules"


def test_risk_language_is_flagged():
    assert draft.draft(T[5], ROSTERS[5], False)["risk"] is True
    assert draft.draft(T[1], ROSTERS[1], False)["risk"] is False

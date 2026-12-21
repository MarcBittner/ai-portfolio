from devops_desk import engine, llm, narrative, ops
from devops_desk.domain import SBY_ID


def _fixture(sid: str = "steady-quarter"):
    p = engine.plan(SBY_ID[sid])
    card = ops.scorecard(p["order"])
    dora_data = ops.dora(p["order"])
    return p, card, dora_data


def test_rule_brief_passes_validator_and_names_three_disciplines():
    p, card, dora_data = _fixture()
    text = narrative.rule_brief(p, card, dora_data)
    allowed = narrative.allowed_numbers(p, card, dora_data, text)
    ok, reason = narrative.validate(text, allowed)
    assert ok, reason
    low = text.lower()
    assert "devops" in low and "database engineering" in low and "cloud security engineering" in low
    assert "7.80" in text and "7.85" in text


def test_validator_rejects_invented_number():
    p, card, dora_data = _fixture()
    text = narrative.rule_brief(p, card, dora_data)
    allowed = narrative.allowed_numbers(p, card, dora_data, text)
    bad = text.replace("84 pages", "1500 pages")
    ok, reason = narrative.validate(bad, allowed)
    assert ok is False
    assert "1500" in reason


def test_validator_rejects_forbidden_claim_and_missing_discipline():
    p, card, dora_data = _fixture()
    text = narrative.rule_brief(p, card, dora_data)
    allowed = narrative.allowed_numbers(p, card, dora_data, text)
    ok, reason = narrative.validate(text + " This plan guarantees zero downtime.", allowed)
    assert ok is False and "forbidden" in reason
    no_security = text.replace("Cloud Security Engineering", "platform work")
    ok, reason = narrative.validate(no_security, allowed)
    assert ok is False and "security" in reason


def test_validator_rejects_length_outside_bounds():
    p, card, dora_data = _fixture()
    text = narrative.rule_brief(p, card, dora_data)
    allowed = narrative.allowed_numbers(p, card, dora_data, text)
    ok, reason = narrative.validate("DevOps Database Security 7.80 7.85", allowed)
    assert ok is False and "length" in reason
    ok, reason = narrative.validate((text + " ") * 3, allowed)
    assert ok is False and "length" in reason


def test_brief_without_model_is_rule_written():
    p, card, dora_data = _fixture()
    out = narrative.brief(p, card, dora_data, False)
    assert out["used_model"] is False
    assert out["source"] == "rule-written brief (model not requested)"
    assert out["text"] == narrative.rule_brief(p, card, dora_data)


def test_brief_model_accepted(monkeypatch):
    p, card, dora_data = _fixture()
    text = narrative.rule_brief(p, card, dora_data)
    monkeypatch.setattr(llm, "enabled", lambda: True)
    monkeypatch.setattr(llm, "chat", lambda system, prompt, visitor="", max_tokens=220: llm.Reply(text, "fallback", "small fallback model"))
    out = narrative.brief(p, card, dora_data, True, "1.2.3.4")
    assert out["used_model"] is True
    assert out["source"] == "small fallback model"
    assert out["note"] == ""


def test_brief_model_rejected_falls_back_to_rules(monkeypatch):
    p, card, dora_data = _fixture()
    text = narrative.rule_brief(p, card, dora_data)
    bad = text.replace("84 pages", "999 pages")
    monkeypatch.setattr(llm, "enabled", lambda: True)
    monkeypatch.setattr(llm, "chat", lambda system, prompt, visitor="", max_tokens=220: llm.Reply(bad, "fallback", "small fallback model"))
    out = narrative.brief(p, card, dora_data, True)
    assert out["used_model"] is False
    assert out["text"] == text
    assert "rejected" in out["source"]
    assert "999" in out["note"]


def test_brief_without_gateway_logs_offline(monkeypatch):
    p, card, dora_data = _fixture()
    monkeypatch.setattr(llm, "enabled", lambda: False)
    out = narrative.brief(p, card, dora_data, True)
    assert out["used_model"] is False
    assert "offline rules" in out["source"]


def test_brief_handles_busy_model(monkeypatch):
    p, card, dora_data = _fixture()
    monkeypatch.setattr(llm, "enabled", lambda: True)

    def busy(system, prompt, visitor="", max_tokens=220):
        raise llm.LimitReached

    monkeypatch.setattr(llm, "chat", busy)
    out = narrative.brief(p, card, dora_data, True)
    assert out["used_model"] is False
    assert "busy" in out["source"]

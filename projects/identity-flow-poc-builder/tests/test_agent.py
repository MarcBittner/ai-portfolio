import pytest

from idflow import agent, corpus, llm
from idflow.llm import Reply


def _fake(monkeypatch, text, tier="fallback"):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: Reply(text, tier, "small CPU model"))


@pytest.fixture
def c():
    return corpus.build("retail-passwordless")


def test_numbers_supported():
    assert agent.numbers_supported("token lifetime of 10 minutes", [10.0, 120.0])
    assert not agent.numbers_supported("covers 5000 users", [10.0, 120.0])


def test_extract_offline_has_no_model(c, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = agent.extract_requirements(c, True, "")
    assert r["source"].startswith("offline rules") and r["agent_ttl_min"] == 10


def test_extract_confirms_and_rejects_field_by_field(c, monkeypatch):
    _fake(monkeypatch, '{"primary_method":"passkey","agent_ttl_min":10,"users_k":120,'
                       '"legacy_hash":"bcrypt"}')
    r = agent.extract_requirements(c, True, "")
    assert r["rejected_fields"] == [] and "all 4 fields confirmed" in r["source"]
    _fake(monkeypatch, '{"primary_method":"magic_link","agent_ttl_min":60,"users_k":120,'
                       '"legacy_hash":"bcrypt"}')
    r = agent.extract_requirements(c, True, "")
    assert r["rejected_fields"] == ["primary_method", "agent_ttl_min"]
    assert r["primary_method"] == "passkey" and r["agent_ttl_min"] == 10


def test_pick_factor_accepts_valid_and_rejects_invalid(c, monkeypatch):
    req = agent.parse_requirements(c.notes)
    _fake(monkeypatch, '{"pick":"totp","reason":"works on any phone"}')
    p = agent.pick_factor(req, True, "")
    assert p["factor"] == "totp" and p["reason"] == "works on any phone"
    _fake(monkeypatch, '{"pick":"sms","reason":"easy"}')
    p = agent.pick_factor(req, True, "")
    assert p["factor"] == "passkey" and "sms" in p["rejected"]
    _fake(monkeypatch, '{"pick":"totp","reason":"covers 5000 users"}')
    assert agent.pick_factor(req, True, "")["factor"] == "passkey"
    _fake(monkeypatch, "not json")
    assert agent.pick_factor(req, True, "")["factor"] == "passkey"


def test_generate_with_model_pick_still_validates(c, monkeypatch):
    _fake(monkeypatch, '{"pick":"totp","reason":"works on any phone"}')
    r = agent.generate(c, use_model=True)
    assert r["status"] == "READY" and r["plan"]["policy"]["stepup_factor"] == "totp"
    assert r["plan"]["flow"]["steps"]["stepup"]["factor"] == "totp"


def test_limit_reached_falls_back(c, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")

    def boom(*a, **k):
        raise llm.LimitReached
    monkeypatch.setattr(llm, "chat", boom)
    r = agent.generate(c, use_model=True)
    assert r["status"] == "READY"
    assert "offline" in r["plan"]["factor"]["source"]


def test_fix_and_rerun_lender():
    f = agent.fix_and_rerun(corpus.sample("lending-agent-assistant"), "scope_escalation")
    assert f["before"]["status"] == "NOT READY" and f["after"]["status"] == "READY"
    assert any("grants" in x for x in f["before"]["failed"])

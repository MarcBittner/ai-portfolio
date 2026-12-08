from meshdebug import llm
from meshdebug.artifacts import build, case_log
from meshdebug.data import get
from meshdebug.diagnose import diagnose, parse_lines


def _fake(text, tier="fallback"):
    return lambda *a, **k: llm.Reply(text, tier, "small fallback model")


def _diag():
    return build(get("alder"))["diagnosis"]


def test_model_wording_kept_when_it_names_the_cause(monkeypatch):
    monkeypatch.setattr(llm, "chat", _fake("Your access policy is dropping that connection; we will add a narrow grant."))
    r = llm.narrate(_diag())
    assert r["text"].startswith("Your access policy") and r["source"] == "small fallback model"


def test_model_wording_rejected_when_it_invents_a_number(monkeypatch):
    monkeypatch.setattr(llm, "chat", _fake("The access policy blocked it; it will be fixed in 20 minutes."))
    r = llm.narrate(_diag())
    assert r["source"].startswith("offline rules (model output rejected")


def test_model_wording_rejected_when_it_names_another_cause(monkeypatch):
    monkeypatch.setattr(llm, "chat", _fake("This is a hardware fault."))
    assert llm.narrate(_diag())["source"].startswith("offline rules (model output rejected")


def test_no_model_answer_is_offline(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: None)
    assert llm.narrate(_diag())["source"] == "offline rules (no model answered)"


def test_limit_reached_is_labelled(monkeypatch):
    def boom(kind):
        def f(*a, **k):
            raise llm.LimitReached(kind)
        return f
    monkeypatch.setattr(llm, "chat", boom("hourly"))
    assert "limit reached" in llm.narrate(_diag())["source"]
    monkeypatch.setattr(llm, "chat", boom("busy"))
    assert "busy" in llm.narrate(_diag())["source"]


def test_429_body_decides_the_kind(monkeypatch):
    import io
    import urllib.error

    def raise429(*a, **k):
        raise urllib.error.HTTPError("u", 429, "busy", {}, io.BytesIO(b'{"error": {"limit": "busy"}}'))
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm.urllib.request, "urlopen", raise429)
    try:
        llm.chat("s", "p")
    except llm.LimitReached as e:
        assert e.kind == "busy"
    else:
        raise AssertionError("expected LimitReached")


def test_theory_needs_known_class_and_verbatim_line(monkeypatch):
    lines = parse_lines("2026-12-01T10:00:00Z edge-7 meshd: peer connections reset\n2026-12-01T10:01:00Z edge-7 netmon: up")
    monkeypatch.setattr(llm, "chat", _fake("product_bug\n2026-12-01T10:00:00Z edge-7 meshd: peer connections reset"))
    t = llm.propose_theory(lines)
    assert t["cause"] == "product_bug" and t["n"] == 1
    monkeypatch.setattr(llm, "chat", _fake("product_bug\nmade up line"))
    assert llm.propose_theory(lines) is None
    monkeypatch.setattr(llm, "chat", _fake("cosmic_rays\n" + lines[0]["line"]))
    assert llm.propose_theory(lines) is None


def test_gateway_offline_tier_is_none(monkeypatch):
    import io
    import json

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    body = json.dumps({"choices": [{"message": {"content": "hi"}}], "x_tier": "offline"}).encode()
    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(body))
    assert llm.chat("s", "p") is None
    assert diagnose(case_log(get("harbor")))["cause"] == "relay_fallback"

import io
import json

from sprawl import llm
from sprawl.data import CUSTOMERS
from sprawl.diagnose import diagnose, narrate
from sprawl.feedback import extract_rules, propose_with_model


def _fake(text, tier="free"):
    return lambda *a, **k: llm.Reply(text, tier, "m")


def test_model_items_kept_only_if_the_quote_is_verbatim_and_category_known(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    notes = [{"id": "X1", "date": "2026-12-01", "side": "customer", "who": "t",
              "text": "Our legal team must sign off first. Lunch is at noon."}]
    good = {"note": "X1", "category": "rollout_risk", "quote": "Our legal team must sign off first."}
    invented = {"note": "X1", "category": "feature_request", "quote": "We need a mobile app."}
    bad_cat = {"note": "X1", "category": "weather", "quote": "Lunch is at noon."}
    monkeypatch.setattr(llm, "chat", _fake("Here: " + json.dumps([good, invented, bad_cat])))
    items, src = propose_with_model(notes, extract_rules(notes))
    assert [i["quote"] for i in items] == [good["quote"]] and items[0]["origin"] == "model" and src == "m"


def test_model_garbage_is_ignored(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", _fake("no json here"))
    items, src = propose_with_model(CUSTOMERS["alder"]["notes"], [])
    assert items == [] and "rejected" in src


def test_narration_must_name_the_cause(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    res = diagnose("2026-11-21T10:02:11Z GET /api/secrets/raw/K?env=prod&path=/a 403 forbidden: no read permission")
    monkeypatch.setattr(llm, "chat", _fake("Probably a network blip."))
    out = narrate(res)
    assert "permission" in out["text"].lower() and "rejected" in out["source"]
    monkeypatch.setattr(llm, "chat", _fake("The identity lacks read access to that folder.", "fallback"))
    out = narrate(res)
    assert out["text"].startswith("The identity") and out["source"] == "m"


def test_gateway_offline_tier_is_discarded(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    body = json.dumps({"choices": [{"message": {"content": "[offline] echo"}}], "x_tier": "offline", "x_label": "offline text"})
    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(body.encode()))
    assert llm.chat("s", "p") is None


def test_busy_429_is_retried_then_gives_up_offline_but_a_visitor_limit_is_not(monkeypatch):
    import urllib.error

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    calls = []

    def busy(*a, **k):
        calls.append(1)
        raise urllib.error.HTTPError("u", 429, "busy", {}, io.BytesIO(b'{"error":{"retryable":true,"retry_after":10}}'))

    monkeypatch.setattr(llm.urllib.request, "urlopen", busy)
    assert llm.chat("s", "p") is None and len(calls) == 3

    def limit(*a, **k):
        raise urllib.error.HTTPError("u", 429, "limit", {}, io.BytesIO(b'{"error":{"limit":"hourly"}}'))

    monkeypatch.setattr(llm.urllib.request, "urlopen", limit)
    import pytest

    with pytest.raises(llm.LimitReached):
        llm.chat("s", "p")

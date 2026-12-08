import json

from fde_tracker import llm
from fde_tracker.data import CUSTOMERS
from fde_tracker.diagnose import diagnose, narrate
from fde_tracker.extract import extract_rules, propose_with_model


def _fake(text, tier="free"):
    return lambda *a, **k: llm.Reply(text, tier, "m")


def test_model_items_kept_only_if_the_quote_is_verbatim(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    notes = [{"id": "X1", "date": "2026-12-01", "side": "customer", "who": "IT",
              "text": "Our legal team has not yet approved the vendor paperwork. Lunch is at noon."}]
    quote = "Our legal team has not yet approved the vendor paperwork."
    good = {"note": "X1", "tag": "security_review", "quote": quote}
    invented = {"note": "X1", "tag": "sla", "quote": "We need 99.99% uptime."}
    bad_tag = {"note": "X1", "tag": "weather", "quote": "Lunch is at noon."}
    monkeypatch.setattr(llm, "chat", _fake("Sure: " + json.dumps([good, invented, bad_tag])))
    items, src = propose_with_model(notes, extract_rules(notes))
    assert [i["tag"] for i in items] == ["security_review"] and items[0]["origin"] == "model" and src == "m"


def test_model_garbage_is_ignored(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", _fake("no json here"))
    items, src = propose_with_model(CUSTOMERS["alder"]["notes"], [])
    assert items == [] and "rejected" in src


def test_narration_must_name_the_cause(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    res = diagnose("2026-11-21T10:02:11Z POST /hooks/intake 401 signature mismatch")
    monkeypatch.setattr(llm, "chat", _fake("Probably a network blip."))
    out = narrate(res)
    assert "signed" in out["text"].lower() and "rejected" in out["source"]
    monkeypatch.setattr(llm, "chat", _fake("The signature check fails; sync the new secret.", "fallback"))
    out = narrate(res)
    assert out["text"].startswith("The signature") and out["source"] == "m"


def test_gateway_offline_tier_is_discarded(monkeypatch):
    import io

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    body = json.dumps({"choices": [{"message": {"content": "[offline] echo"}}], "x_tier": "offline",
                       "x_label": "offline text"})
    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(body.encode()))
    assert llm.chat("s", "p") is None

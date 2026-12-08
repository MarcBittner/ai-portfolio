import io
import json

from scoping import assist, llm


def _fake(text, tier="free"):
    return lambda *a, **k: llm.Reply(text, tier, "m")


def test_brief_keeps_model_text_only_if_every_number_is_in_the_facts(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    facts = "Intake: 63.2 expected hours a week"
    monkeypatch.setattr(llm, "chat", _fake("Start with intake, about 63.2 hours a week."))
    assert assist.brief(facts, "v", "base", ["start with intake", "63.2"])["text"].startswith("Start with intake")
    monkeypatch.setattr(llm, "chat", _fake("Start with intake, about 99 hours a week."))
    out = assist.brief(facts, "v", "base", ["start with intake", "63.2"])
    assert out["text"] == "base" and "rejected" in out["source"]
    monkeypatch.setattr(llm, "chat", _fake("Start somewhere, 63.2 hours."))
    assert assist.brief(facts, "v", "base", ["start with intake", "63.2"])["text"] == "base"


def test_suggest_accepts_only_known_labels(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    items = [{"text": "t1", "label": "a"}, {"text": "t2", "label": "b"}]
    answers = iter(["a", "banana"])
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply(next(answers), "fallback", "small model"))
    out = assist.suggest(["a", "b"], items, "v")
    assert [r["accepted"] for r in out["rows"]] == [True, False] and out["rows"][0]["correct"]
    assert out["source"] == "small model"


def test_suggest_stops_at_the_visitor_limit(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")

    def boom(*a, **k):
        raise llm.LimitReached

    monkeypatch.setattr(llm, "chat", boom)
    assert "limit" in assist.suggest(["a"], [{"text": "t", "label": "a"}], "v")["source"]


def test_gateway_offline_tier_is_discarded(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    body = json.dumps({"choices": [{"message": {"content": "[offline] echo"}}], "x_tier": "offline", "x_label": "offline text"})
    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(body.encode()))
    assert llm.chat("s", "p") is None

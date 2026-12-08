import json

from releasegate import llm

FACTS = {"subscriptions": 1, "dead_letter": False}


def test_offline_template_when_no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    n = llm.explain("t", "svc", FACTS, "fix", "why")
    assert n.tier == "offline" and "svc" in n.text and n.grounded


def test_grounded_reply_is_kept(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "_gateway", lambda s, p, v: ("The one subscription retries forever.", "fallback", "Qwen"))
    n = llm.explain("t", "svc", FACTS, "fix", "why")
    assert n.tier == "fallback" and n.label == "Qwen" and n.text.startswith("The one")


def test_ungrounded_number_is_rejected(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "_gateway", lambda s, p, v: ("It will lose 4000 payments.", "fallback", "Qwen"))
    n = llm.explain("t", "svc", FACTS, "fix", "why")
    assert not n.grounded and "rejected" in n.label and "svc" in n.text


def test_gateway_error_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")

    def boom(s, p, v):
        raise OSError("down")

    monkeypatch.setattr(llm, "_gateway", boom)
    assert llm.explain("t", "svc", FACTS, "fix", "why").tier == "offline"


def test_offline_tier_from_gateway(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "_gateway", lambda s, p, v: ("canned", "offline", "offline tier"))
    n = llm.explain("t", "svc", FACTS, "fix", "why")
    assert n.tier == "offline" and n.text != "canned"
    json.dumps(n.__dict__)


def test_429_is_retried_once(monkeypatch):
    import io
    import urllib.error
    import urllib.request

    calls = []

    class Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def fake(req, timeout):
        calls.append(1)
        if len(calls) == 1:
            raise urllib.error.HTTPError("u", 429, "busy", {"Retry-After": "0"}, None)
        return Resp(json.dumps({"choices": [{"message": {"content": "ok"}}], "x_tier": "fallback", "x_label": "L"}).encode())

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(urllib.request, "urlopen", fake)
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    assert llm._gateway("s", "p", "v")[0] == "ok" and len(calls) == 2

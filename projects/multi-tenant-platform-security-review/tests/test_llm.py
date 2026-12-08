import io
import json

from platsec import llm


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _reply(tier, text="model text"):
    body = {"choices": [{"message": {"content": text}}], "x_tier": tier, "x_label": "gateway label"}
    return lambda *a, **k: _Resp(json.dumps(body).encode())


def test_gateway_offline_tier_uses_local_template(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw.invalid")
    monkeypatch.setattr(llm.urllib.request, "urlopen", _reply("offline", "[offline] echo of the prompt"))
    out = llm.chat("s", "p", "template text")
    assert out["text"] == "template text" and out["tier"] == "offline"


def test_fallback_tier_is_labelled(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw.invalid")
    monkeypatch.setattr(llm.urllib.request, "urlopen", _reply("fallback"))
    out = llm.chat("s", "p", "template text")
    assert out["text"] == "model text" and out["tier"] == "fallback" and out["label"]


def test_no_gateway_is_labelled_offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert llm.chat("s", "p", "t")["tier"] == "offline"


def test_busy_gateway_is_retried_then_labelled(monkeypatch):
    import urllib.error
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw.invalid")
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    calls = []

    def busy(*a, **k):
        calls.append(1)
        raise urllib.error.HTTPError("u", 429, "busy", {}, io.BytesIO(b'{"error":{"limit":"busy","retry_after":1}}'))

    monkeypatch.setattr(llm.urllib.request, "urlopen", busy)
    out = llm.chat("s", "p", "template text")
    assert len(calls) == 4 and out["text"] == "template text" and "busy" in out["label"]


def test_hourly_limit_is_not_retried(monkeypatch):
    import urllib.error
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw.invalid")
    calls = []

    def limited(*a, **k):
        calls.append(1)
        raise urllib.error.HTTPError("u", 429, "x", {}, io.BytesIO(b'{"error":{"limit":"hourly"}}'))

    monkeypatch.setattr(llm.urllib.request, "urlopen", limited)
    out = llm.chat("s", "p", "t")
    assert len(calls) == 1 and "rate limit" in out["label"]

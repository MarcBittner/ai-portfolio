import io
import json
import urllib.error

import pytest

from integration_sandbox import llm


class Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def busy(retryable=True):
    body = json.dumps({"error": {"limit": "busy", "retryable": retryable, "retry_after": 0}}).encode()
    return urllib.error.HTTPError("u", 429, "busy", {}, io.BytesIO(body))


def ok():
    return Resp(json.dumps({"choices": [{"message": {"content": " hi "}}], "x_tier": "fallback", "x_label": "small"}).encode())


def test_retryable_429_is_retried_once(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://g")
    calls = [busy(), ok()]

    def fake(*a, **k):
        r = calls.pop(0)
        if isinstance(r, Exception):
            raise r
        return r

    monkeypatch.setattr(llm.urllib.request, "urlopen", fake)
    assert llm.chat("s", "p").text == "hi" and not calls


def test_hard_limit_raises(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://g")

    def fake(*a, **k):
        raise busy(retryable=False)

    monkeypatch.setattr(llm.urllib.request, "urlopen", fake)
    with pytest.raises(llm.LimitReached):
        llm.chat("s", "p")


def test_no_gateway_is_offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert llm.chat("s", "p") is None

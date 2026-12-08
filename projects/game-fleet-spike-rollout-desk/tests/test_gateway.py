import io
import json
import urllib.error

import pytest

from gamefleet import gateway


def _err(code, body):
    return urllib.error.HTTPError("u", code, "x", {}, io.BytesIO(json.dumps(body).encode()))


class _Ok:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self):
        return json.dumps({"choices": [{"message": {"content": "hi"}}], "x_tier": "fallback", "x_label": "L"}).encode()


def test_busy_429_is_retried_then_succeeds(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://g")
    monkeypatch.setattr(gateway.time, "sleep", lambda s: None)
    calls = iter([_err(429, {"error": {"limit": "busy", "retryable": True, "retry_after": 1}}), _Ok()])

    def fake(req, timeout):
        r = next(calls)
        if isinstance(r, Exception):
            raise r
        return r
    monkeypatch.setattr(gateway.urllib.request, "urlopen", fake)
    assert gateway.chat("s", "p") == ("hi", "fallback", "L")


def test_persistent_busy_and_allowance_messages(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://g")
    monkeypatch.setenv("LLM_BUSY_RETRIES", "1")
    monkeypatch.setattr(gateway.time, "sleep", lambda s: None)

    def busy(req, timeout):
        raise _err(429, {"error": {"limit": "busy", "retryable": True}})
    monkeypatch.setattr(gateway.urllib.request, "urlopen", busy)
    with pytest.raises(gateway.GatewayError, match="busy"):
        gateway.chat("s", "p")

    def hourly(req, timeout):
        raise _err(429, {"error": {"limit": "hourly"}})
    monkeypatch.setattr(gateway.urllib.request, "urlopen", hourly)
    with pytest.raises(gateway.GatewayError, match="allowance"):
        gateway.chat("s", "p")

import io
import json
import urllib.error

import pytest

from dataroom import gateway


def _err(code, body):
    return urllib.error.HTTPError("u", code, "x", {}, io.BytesIO(json.dumps(body).encode()))


@pytest.fixture(autouse=True)
def _gw(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(gateway.time, "sleep", lambda s: None)


def test_busy_is_retried_then_reported(monkeypatch):
    calls = []

    def fake(req, timeout):
        calls.append(1)
        raise _err(429, {"error": {"retryable": True, "retry_after": 1}})
    monkeypatch.setattr(gateway, "_once", fake)
    with pytest.raises(gateway.GatewayError, match="busy"):
        gateway.chat("s", "p")
    assert len(calls) == 2


def test_busy_then_ok(monkeypatch):
    seq = [_err(429, {"error": {"retryable": True}}),
           {"choices": [{"message": {"content": "hi"}}], "x_tier": "fallback", "x_label": "small model"}]

    def fake(req, timeout):
        v = seq.pop(0)
        if isinstance(v, Exception):
            raise v
        return v
    monkeypatch.setattr(gateway, "_once", fake)
    assert gateway.chat("s", "p")["label"] == "small model"


def test_allowance_used_up(monkeypatch):
    def fake(req, timeout):
        raise _err(429, {"error": {"limit": "hourly"}})
    monkeypatch.setattr(gateway, "_once", fake)
    with pytest.raises(gateway.GatewayError, match="allowance"):
        gateway.chat("s", "p")


def test_offline_tier_is_refused(monkeypatch):
    monkeypatch.setattr(gateway, "_once", lambda req, timeout: {"x_tier": "offline", "choices": []})
    with pytest.raises(gateway.GatewayError, match="offline"):
        gateway.chat("s", "p")

import json
import urllib.error

import pytest

from mediagen import llm


def test_no_gateway_url_is_unavailable(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    with pytest.raises(llm.GatewayUnavailable):
        llm.chat("s", "p")


def test_busy_gateway_is_reported_as_busy(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")

    def busy(*a, **k):
        raise urllib.error.HTTPError("http://gw", 429, "busy", {}, None)

    monkeypatch.setattr(llm.urllib.request, "urlopen", busy)
    with pytest.raises(llm.GatewayUnavailable, match="busy"):
        llm.chat("s", "p")


class _Resp:
    def __init__(self, tier):
        self.body = json.dumps(
            {"model": "m", "choices": [{"message": {"content": " hi "}}], "x_tier": tier, "x_label": "L"}
        )

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self):
        return self.body.encode()


def test_tier_and_label_passed_through_and_offline_rejected(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda *a, **k: _Resp("fallback"))
    assert llm.chat("s", "p") == ("hi", {"tier": "fallback", "model": "m", "label": "L"})
    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda *a, **k: _Resp("offline"))
    with pytest.raises(llm.GatewayUnavailable):
        llm.chat("s", "p")

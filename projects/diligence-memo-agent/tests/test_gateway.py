import io
import json
import urllib.error
import urllib.request

import pytest

from dmemo import gateway


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _reply(tier):
    body = {"choices": [{"message": {"content": "hi"}}], "x_tier": tier, "x_label": f"{tier} model"}
    return _Resp(json.dumps(body).encode())


def test_unconfigured_is_offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    with pytest.raises(gateway.GatewayError, match="offline"):
        gateway.chat("s", "p")


def test_label_and_tier_are_passed_through(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw/")
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: _reply("fallback"))
    r = gateway.chat("s", "p", visitor="v")
    assert r == {"text": "hi", "tier": "fallback", "label": "fallback model"}


def test_offline_tier_is_an_error_not_an_answer(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: _reply("offline"))
    with pytest.raises(gateway.GatewayError, match="no language model"):
        gateway.chat("s", "p")


def test_429_is_reported(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")

    def boom(*a, **k):
        raise urllib.error.HTTPError("http://gw", 429, "x", {}, None)
    monkeypatch.setattr(urllib.request, "urlopen", boom)
    with pytest.raises(gateway.GatewayError, match="allowance"):
        gateway.chat("s", "p")


def test_first_json_finds_object_in_prose():
    assert gateway.first_json('Sure! {"a": {"b": 1}} done') == {"a": {"b": 1}}
    assert gateway.first_json("no json") is None

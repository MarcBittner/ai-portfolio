import io
import json
import urllib.error

import pytest

from cashapp import llm


class Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def busy():
    return urllib.error.HTTPError("u", 429, "busy", {}, io.BytesIO(b'{"error":{"limit":"busy"}}'))


def setup(monkeypatch, outcomes):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setenv("LLM_BUSY_WAIT", "0")
    it = iter(outcomes)

    def fake(req, timeout):
        o = next(it)
        if isinstance(o, Exception):
            raise o
        return Resp(json.dumps(o).encode())

    monkeypatch.setattr(llm.urllib.request, "urlopen", fake)


OK = {"choices": [{"message": {"content": "B"}}], "x_tier": "fallback", "model": "m", "x_label": "small"}


def test_busy_gateway_is_retried_then_answers(monkeypatch):
    setup(monkeypatch, [busy(), OK])
    assert llm.chat("s", "p").text == "B"


def test_persistently_busy_gateway_gives_up(monkeypatch):
    setup(monkeypatch, [busy(), busy(), busy()])
    with pytest.raises(llm.Unavailable, match="busy"):
        llm.chat("s", "p")


def test_offline_tier_is_unavailable(monkeypatch):
    setup(monkeypatch, [{**OK, "x_tier": "offline"}])
    with pytest.raises(llm.Unavailable):
        llm.chat("s", "p")

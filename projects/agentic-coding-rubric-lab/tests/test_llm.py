import io
import json
import urllib.error

import pytest

from agentic_coding_rubric_lab import llm


def _err(limit):
    return urllib.error.HTTPError("u", 429, "busy", {}, io.BytesIO(json.dumps({"error": {"limit": limit}}).encode()))


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


OK = json.dumps({"choices": [{"message": {"content": "hi"}}], "x_tier": "fallback", "x_label": "small"}).encode()


@pytest.fixture(autouse=True)
def gateway(monkeypatch):
    monkeypatch.setattr(llm, "URL", "http://gw")
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)


def test_unset_gateway_raises(monkeypatch):
    monkeypatch.setattr(llm, "URL", "")
    with pytest.raises(llm.GatewayError):
        llm.chat("s", "p")


def test_busy_is_retried_then_succeeds(monkeypatch):
    calls = iter([_err("busy"), _Resp(OK)])

    def fake(req, timeout):
        r = next(calls)
        if isinstance(r, Exception):
            raise r
        return r

    monkeypatch.setattr(llm.urllib.request, "urlopen", fake)
    assert llm.chat("s", "p") == ("hi", "fallback", "small")


def test_visitor_allowance_is_not_retried(monkeypatch):
    n = []

    def fake(req, timeout):
        n.append(1)
        raise _err("hourly")

    monkeypatch.setattr(llm.urllib.request, "urlopen", fake)
    with pytest.raises(llm.GatewayError, match="allowance"):
        llm.chat("s", "p")
    assert len(n) == 1

import json

import pytest

from canary import llm

SCN = {"service": "svc", "weight": 25, "change": {"summary": "s", "ref_from": "rel-1", "ref_to": "rel-2"}}
RES = {"verdict": "hold", "reasons": ["CPU per request 86 ms against 38 ms baseline."]}


def test_offline_template_when_no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    n = llm.change_record(SCN, RES)
    assert n.tier == "offline" and "svc" in n.text and n.grounded


def test_grounded_reply_is_kept(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "_gateway", lambda p, v: ("Hold at 25% because CPU per request is 86 ms.", "fallback", "Qwen"))
    n = llm.change_record(SCN, RES)
    assert n.tier == "fallback" and n.label == "Qwen" and n.text.startswith("Hold")


def test_ungrounded_number_is_rejected(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "_gateway", lambda p, v: ("It will lose 4000 requests.", "fallback", "Qwen"))
    n = llm.change_record(SCN, RES)
    assert not n.grounded and "rejected" in n.label and "svc" in n.text


def test_reply_without_the_verdict_is_rejected(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "_gateway", lambda p, v: ("The new serializer is being tested.", "fallback", "Qwen"))
    n = llm.change_record(SCN, RES)
    assert not n.grounded and "does not state the verdict" in n.label


def test_truncated_tail_is_trimmed(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "_gateway", lambda p, v: ("Hold the canary at 25% because CPU per request is 86 ms. The fix", "fallback", "Qwen"))
    assert llm.change_record(SCN, RES).text.endswith("86 ms.")


def test_gateway_error_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")

    def boom(p, v):
        raise OSError("down")

    monkeypatch.setattr(llm, "_gateway", boom)
    assert llm.change_record(SCN, RES).tier == "offline"


def test_offline_tier_from_gateway(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "_gateway", lambda p, v: ("canned", "offline", "offline tier"))
    n = llm.change_record(SCN, RES)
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
    assert llm._gateway("p", "v")[0] == "ok" and len(calls) == 2


LEAK = {"verdict": "rollback", "reasons": ["14 requests reached the canary without mTLS, 0 on the baseline. Security gate: no override."]}


@pytest.mark.parametrize("reply", [
    "Verdict: rollback. Reason: The 14 canary handshakes were successful, but the baseline had zero, indicating a critical security issue.",
    "Roll back: the canary served 14 encrypted requests and the baseline 0.",
    "Roll back: there were no plaintext requests on the canary.",
    "rollback. mTLS is enforced, but 14 out of 14 requests failed, indicating the change should be rolled back.",
])
def test_mtls_gap_misreported_is_rejected(monkeypatch, reply):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "_gateway", lambda p, v: (reply, "fallback", "Qwen"))
    n = llm.change_record(SCN, LEAK)
    assert not n.grounded and "contradicts" in n.label and "without mTLS" in n.text


def test_correct_leak_record_is_kept(monkeypatch):
    reply = "Roll back: 14 requests reached the canary without mTLS, 0 on the baseline."
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "_gateway", lambda p, v: (reply, "fallback", "Qwen"))
    assert llm.change_record(SCN, LEAK).text == reply


def test_thin_window_called_enough_is_rejected(monkeypatch):
    res = {"verdict": "hold", "reasons": ["Only 40 canary requests, 600 needed for a verdict. Extend the window; do not promote or roll back on this."]}
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "_gateway", lambda p, v: ("hold. Only 40 canary requests meet the requirement of 600.", "fallback", "Qwen"))
    n = llm.change_record(SCN, res)
    assert not n.grounded and "contradicts" in n.label

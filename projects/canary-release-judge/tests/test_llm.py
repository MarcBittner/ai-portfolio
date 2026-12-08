import json

from canary import llm

SCN = {"service": "svc", "weight": 25, "change": {"summary": "s", "ref_from": "rel-1", "ref_to": "rel-2"}}
RES = {"verdict": "hold", "reasons": ["Tokens per request 4300 against 1900 baseline."]}


def test_offline_template_when_no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    n = llm.change_record(SCN, RES)
    assert n.tier == "offline" and "svc" in n.text and n.grounded


def test_grounded_reply_is_kept(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "_gateway", lambda p, v: ("Hold at 25% because tokens per request is 4300.", "fallback", "Qwen"))
    n = llm.change_record(SCN, RES)
    assert n.tier == "fallback" and n.label == "Qwen" and n.text.startswith("Hold")


def test_ungrounded_number_is_rejected(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "_gateway", lambda p, v: ("It will lose 4000 requests.", "fallback", "Qwen"))
    n = llm.change_record(SCN, RES)
    assert not n.grounded and "rejected" in n.label and "svc" in n.text


def test_reply_without_the_verdict_is_rejected(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "_gateway", lambda p, v: ("The new prompt is being tested.", "fallback", "Qwen"))
    n = llm.change_record(SCN, RES)
    assert not n.grounded and "does not state the verdict" in n.label


def test_truncated_tail_is_trimmed(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "_gateway", lambda p, v: ("Hold the canary at 25% because tokens per request is 4300. The fix", "fallback", "Qwen"))
    assert llm.change_record(SCN, RES).text.endswith("4300.")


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

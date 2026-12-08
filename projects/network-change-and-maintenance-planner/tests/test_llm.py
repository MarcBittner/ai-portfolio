import json

from netchange import llm
from netchange import triage as tg


class Resp:
    def __init__(self, body):
        self.body = body

    def read(self):
        return json.dumps(self.body).encode()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def reply(text, tier="fallback", label="small model"):
    return Resp({"choices": [{"message": {"content": text}}], "x_tier": tier, "x_label": label})


def use(monkeypatch, r):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda *a, **k: r)


def test_no_gateway_gives_template(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    out = llm.narrate("facts 3", "template")
    assert out.text == "template" and out.tier == "offline"


def test_grounded_reply_is_shown_with_its_tier(monkeypatch):
    use(monkeypatch, reply("Four links leave service."))
    out = llm.narrate("4 links leave service", "template")
    assert out.text.startswith("Four") and out.tier == "fallback" and out.grounded


def test_reply_with_an_invented_number_is_rejected(monkeypatch):
    use(monkeypatch, reply("Seventy links: 70."))
    out = llm.narrate("4 links", "template")
    assert out.text == "template" and not out.grounded and "rejected" in out.label


def test_offline_tier_uses_template(monkeypatch):
    use(monkeypatch, reply("anything", tier="offline", label="offline"))
    assert llm.narrate("4 links", "template").text == "template"


def test_unreachable_gateway_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")

    def boom(*a, **k):
        raise OSError("down")

    monkeypatch.setattr(llm.urllib.request, "urlopen", boom)
    assert llm.narrate("4 links", "template").tier == "offline"


def test_opinion_agrees_differs_and_rejects(monkeypatch):
    case = tg.CASES["optic_degraded-a"]
    use(monkeypatch, reply("optic_degraded"))
    assert llm.opinion(case, "optic_degraded")["status"] == "agrees"
    use(monkeypatch, reply("Cause: congestion"))
    o = llm.opinion(case, "optic_degraded")
    assert o["status"] == "differs" and o["cause"] == "congestion"
    use(monkeypatch, reply("the sun"))
    assert llm.opinion(case, "optic_degraded")["status"] == "rejected"


def test_opinion_without_gateway_is_labelled(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    o = llm.opinion(tg.CASES["noise-a"], "noise")
    assert o["status"] == "offline" and "no gateway" in o["label"]


def http_error(code, body):
    import io
    import urllib.error

    return urllib.error.HTTPError("http://gw", code, "x", {}, io.BytesIO(json.dumps(body).encode()))


def test_busy_lane_is_retried_once_then_labelled_busy(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    calls = []

    def busy(*a, **k):
        calls.append(1)
        raise http_error(429, {"error": {"limit": "busy", "retryable": True, "retry_after": 10}})

    monkeypatch.setattr(llm.urllib.request, "urlopen", busy)
    out = llm.narrate("4 links", "template")
    assert len(calls) == 2 and out.text == "template" and "busy" in out.label


def test_busy_then_free_lane_answers(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    seq = iter([http_error(429, {"error": {"limit": "busy", "retryable": True}}), reply("Four links.")])

    def go(*a, **k):
        r = next(seq)
        if isinstance(r, Exception):
            raise r
        return r

    monkeypatch.setattr(llm.urllib.request, "urlopen", go)
    assert llm.narrate("4 links", "template").text == "Four links."


def test_visitor_limit_is_labelled_as_such(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")

    def limited(*a, **k):
        raise http_error(429, {"error": {"limit": "hourly"}})

    monkeypatch.setattr(llm.urllib.request, "urlopen", limited)
    assert "visitor limit" in llm.narrate("4 links", "template").label

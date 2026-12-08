import json

from rollout import data, llm
from rollout import reqs as rq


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


def test_no_gateway_gives_template(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    out = llm.narrate("facts 3", "template")
    assert out.text == "template" and out.tier == "offline"


def test_grounded_reply_is_shown_with_its_tier(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda *a, **k: reply("Three devices reach the host."))
    out = llm.narrate("3 devices reach host", "template")
    assert out.text.startswith("Three") and out.tier == "fallback" and out.grounded


def test_reply_with_an_invented_number_is_rejected(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda *a, **k: reply("Seventy devices reach it: 70."))
    out = llm.narrate("3 devices reach host", "template")
    assert out.text == "template" and not out.grounded and "rejected" in out.label


def test_offline_tier_and_network_error_fall_back(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda *a, **k: reply("x", tier="offline", label="offline text"))
    assert llm.narrate("f", "template").text == "template"

    def boom(*a, **k):
        raise OSError("down")

    monkeypatch.setattr(llm.urllib.request, "urlopen", boom)
    assert "unreachable" in llm.narrate("f", "template").label


def _map(monkeypatch, text, note="n1"):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda *a, **k: reply(text))
    reqs = rq.parse(data.get("freightco")["requirements"])
    return llm.map_note(note, "sentence", reqs)


def test_mapping_agrees_when_the_pick_is_a_reviewed_line(monkeypatch):
    assert _map(monkeypatch, "1.")["status"] == "agrees"
    assert _map(monkeypatch, "3", "n2")["status"] == "agrees"


def test_mapping_flags_a_valid_but_different_pick(monkeypatch):
    r = _map(monkeypatch, "4")
    assert r["status"] == "differs" and r["expected"] == ["allow group:eng -> orders-db:5432 [n1]"]


def test_mapping_rejects_garbage_and_out_of_range(monkeypatch):
    assert _map(monkeypatch, "Sure, engineers need it")["status"] == "rejected"
    assert _map(monkeypatch, "99")["status"] == "rejected"


def test_mapping_offline_and_rate_limit(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert llm.map_note("n1", "s", rq.parse("allow group:eng -> orders-db:1 [n1]"))["status"] == "offline"
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")

    def limited(*a, **k):
        raise llm.urllib.error.HTTPError("http://gw", 429, "limit", {}, None)

    monkeypatch.setattr(llm.urllib.request, "urlopen", limited)
    r = llm.map_note("n1", "s", rq.parse("allow group:eng -> orders-db:1 [n1]"))
    assert r["status"] == "offline" and "limit" in r["label"]

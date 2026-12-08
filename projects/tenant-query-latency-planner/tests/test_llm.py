import json

from tqlp import llm
from tqlp.data import generate
from tqlp.planner import plan


def scn():
    s = generate("agent-burst")
    return s, plan(s["tenants"], s["workers"], s["budget"])


def test_template_has_only_computed_numbers():
    s, p = scn()
    note = llm.change_request(s, p)
    assert note.tier == "offline" and note.text == llm.facts_text(s, p) and "7.5" in note.text


def test_grounding_check():
    assert llm.grounded("Cap agent at 7 queries per second.", "agent at 7 queries per second")
    assert not llm.grounded("Cap agent at 9 queries.", "agent at 7 queries")


class FakeResp:
    def __init__(self, text, tier="fallback"):
        self.body = json.dumps({"choices": [{"message": {"content": text}}], "x_tier": tier, "x_label": "test model"}).encode()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self):
        return self.body


def test_model_reply_accepted_or_rejected(monkeypatch):
    s, p = scn()
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda *a, **k: FakeResp("Cap the agent tenant at 7 queries per second and give each tenant its own workers."))
    assert llm.change_request(s, p).grounded
    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda *a, **k: FakeResp("Cap the agent tenant at 77 queries per second and give each tenant its own workers."))
    n = llm.change_request(s, p)
    assert not n.grounded and n.text == llm.facts_text(s, p)


def test_gateway_down_falls_back(monkeypatch):
    s, p = scn()
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")

    def boom(*a, **k):
        raise OSError("down")

    monkeypatch.setattr(llm.urllib.request, "urlopen", boom)
    assert "unreachable" in llm.change_request(s, p).label

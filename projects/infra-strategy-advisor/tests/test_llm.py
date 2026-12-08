import json

from stratadv import llm
from stratadv import roadmap as rm
from stratadv import triage as tg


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


FACTS = [{"id": "F1", "text": "#1 right-size: saves 77236 USD per month, 3 weeks"}, {"id": "F2", "text": "2 tenants exhausted budget"}]


def test_no_gateway_gives_template(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    out = llm.rationale(FACTS, "template")
    assert out.text == "template" and out.tier == "offline"


def test_cited_reply_is_shown_with_tier(monkeypatch):
    use(monkeypatch, reply("Right-size first, it saves 77236 USD per month [F1]."))
    out = llm.rationale(FACTS, "template")
    assert out.text.startswith("Right-size") and out.tier == "fallback" and out.grounded and "small model" in out.label


def test_invented_number_is_rejected(monkeypatch):
    use(monkeypatch, reply("Right-size first, it saves 90000 USD per month [F1]."))
    out = llm.rationale(FACTS, "template")
    assert out.text == "template" and not out.grounded and "rejected" in out.label and "90000" in out.reason


def test_uncited_and_unknown_cites_rejected():
    assert "no fact citation" in llm.check_cited("Do it.", FACTS)
    assert "not a fact" in llm.check_cited("Do it [F7].", FACTS)
    assert llm.check_cited("Two tenants, 2 of them [F2].", FACTS) == ""
    assert "which is not in the cited" in llm.check_cited("Saves 77236 [F2].", FACTS)


def test_offline_tier_shows_template(monkeypatch):
    use(monkeypatch, reply("ignored", tier="offline", label="offline text"))
    assert llm.rationale(FACTS, "template").tier == "offline"


def test_gateway_error_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")

    def boom(*a, **k):
        raise OSError("down")

    monkeypatch.setattr(llm.urllib.request, "urlopen", boom)
    out = llm.rationale(FACTS, "template")
    assert out.text == "template" and "unreachable" in out.label


def test_opinion_agrees_differs_rejected(monkeypatch):
    case = tg.CASES["INC-201"]
    use(monkeypatch, reply("autoscaler_ceiling"))
    assert llm.opinion(case, "autoscaler_ceiling")["status"] == "agrees"
    use(monkeypatch, reply("dns_conntrack"))
    assert llm.opinion(case, "autoscaler_ceiling")["status"] == "differs"
    use(monkeypatch, reply("it is the network"))
    assert llm.opinion(case, "autoscaler_ceiling")["status"] == "rejected"


def test_narrate_rejects_extra_number(monkeypatch):
    use(monkeypatch, reply("Cause found with 999 errors."))
    out = llm.narrate("cause: x. 12 errors", "template")
    assert out.text == "template" and not out.grounded


def test_real_facts_round_trip():
    r = rm.rank((1, 1, 1))
    fs = rm.facts(r)
    assert llm.check_cited("Right-size first [F1].", fs) == ""


def test_timeout_is_labelled(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")

    def slow(*a, **k):
        raise TimeoutError("timed out")

    monkeypatch.setattr(llm.urllib.request, "urlopen", slow)
    assert "in time" in llm.rationale(FACTS, "template").label

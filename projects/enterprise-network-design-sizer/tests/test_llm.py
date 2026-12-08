import json

from sizer import data, llm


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
    notes = data.CUSTOMERS["cedar-point"]["notes"]
    use(monkeypatch, reply("security_compliance"))
    assert llm.opinion(notes, "security_compliance")["status"] == "agrees"
    use(monkeypatch, reply("Pain: reliability"))
    o = llm.opinion(notes, "security_compliance")
    assert o["status"] == "differs" and o["pain"] == "reliability"
    use(monkeypatch, reply("the sun"))
    assert llm.opinion(notes, "security_compliance")["status"] == "rejected"


def test_opinion_without_gateway_is_labelled(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    o = llm.opinion(data.CUSTOMERS["mesa-verde"]["notes"], "reliability")
    assert o["status"] == "offline" and "no gateway" in o["label"]

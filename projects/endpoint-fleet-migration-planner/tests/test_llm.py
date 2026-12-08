import json

from fleetmig import diagnose as dg
from fleetmig import llm
from fleetmig.data import FLEET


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


def dev(cause):
    d = next(x for x in FLEET if x["truth"] == cause)
    return d, dg.diagnose(d)


def test_no_gateway_template():
    d, x = dev("agent_stopped")
    out = llm.note_for(d, x)
    assert out.tier == "offline" and d["id"] in out.text


def test_ungrounded_number_rejected(monkeypatch):
    d, x = dev("agent_stopped")
    use(monkeypatch, reply("Service down for 9999 hours."))
    out = llm.note_for(d, x)
    assert not out.grounded and "9999" not in out.text


def test_opinion_agrees_and_differs(monkeypatch):
    d, x = dev("tls_inspection")
    use(monkeypatch, reply("tls_inspection"))
    assert llm.opinion(d, x)["status"] == "agrees"
    use(monkeypatch, reply("agent_stopped"))
    assert llm.opinion(d, x)["status"] == "differs"
    use(monkeypatch, reply("it is the weather"))
    assert llm.opinion(d, x)["status"] == "rejected"


def test_model_sql_used_only_if_it_lints(monkeypatch):
    use(monkeypatch, reply("SELECT 1 FROM disk_encryption WHERE encrypted = 1;"))
    r = llm.draft_policy("disk encryption", "macos")
    assert r["source"] == "model" and r["tier"] == "fallback"
    use(monkeypatch, reply("SELECT 1 FROM made_up_table;"))
    r = llm.draft_policy("disk encryption", "macos")
    assert r["source"] == "template" and "failed lint" in r["label"] and r["model_sql"]


def test_gateway_failure_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")

    def boom(*a, **k):
        raise OSError("down")

    monkeypatch.setattr(llm.urllib.request, "urlopen", boom)
    r = llm.draft_policy("disk encryption", "linux")
    assert r["source"] == "template" and "unreachable" in r["label"]

import json

from factory import llm
from factory.engine import Engine


class FakeResp:
    def __init__(self, body):
        self.body = body

    def read(self):
        return json.dumps(self.body).encode()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def gateway(tier, text, label=""):
    return FakeResp({"choices": [{"message": {"content": text}}], "model": "m", "x_tier": tier,
                     "x_label": label, "usage": {"prompt_tokens": 20, "completion_tokens": 8}})


def test_triage_uses_model_and_labels_the_tier(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr("urllib.request.urlopen",
                        lambda *a, **k: gateway("fallback", 'backend', "Qwen 3B"))
    eng = Engine()
    run = eng.start(use_llm=True, tasks=["T1"], wait=True)
    triage = eng.snapshot(run.id)["tasks"][0]["triage"]
    assert triage["tier"] == "fallback: Qwen 3B"
    assert triage["detail"].startswith("area=backend risk=low (model agrees")


def test_rules_win_when_the_model_disagrees(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: gateway("free", "docs"))
    eng = Engine()
    run = eng.start(use_llm=True, tasks=["T2"], wait=True)
    detail = eng.snapshot(run.id)["tasks"][0]["triage"]["detail"]
    assert "area=deps risk=low (model said docs; the rules disagree and win)" in detail


def test_garbage_model_output_falls_back_to_rules(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: gateway("fallback", "no idea"))
    eng = Engine()
    run = eng.start(use_llm=True, tasks=["T1"], wait=True)
    assert "model output rejected" in eng.snapshot(run.id)["tasks"][0]["triage"]["detail"]


def test_offline_gateway_tier_is_treated_as_unavailable(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: gateway("offline", "canned"))
    eng = Engine()
    run = eng.start(use_llm=True, tasks=["T1"], wait=True)
    st = eng.snapshot(run.id)["tasks"][0]["triage"]
    assert st["tier"] == "rules" and "unavailable" in st["detail"]


def test_model_is_called_only_for_the_listed_tickets(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    calls = []
    monkeypatch.setattr("urllib.request.urlopen",
                        lambda *a, **k: calls.append(1) or gateway("free", "cli"))
    eng = Engine()
    eng.start(use_llm=True, wait=True)
    assert len(calls) == 3 + 2


def test_model_reviewer_comment_is_labelled_and_never_decides(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr("urllib.request.urlopen",
                        lambda *a, **k: gateway("fallback", "Looks fine, ship it.", "Qwen 3B"))
    eng = Engine()
    run = eng.start(use_llm=True, tasks=["T7"], wait=True)
    t = eng.snapshot(run.id)["tasks"][0]
    assert t["attempts"][0]["review"]["status"] == "failed"
    second = t["attempts"][1]["review"]
    assert "model reviewer says: Looks fine, ship it." in second["detail"]
    assert second["tier"] == "fallback: Qwen 3B"


def test_no_gateway_means_rules_only(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert llm.configured() is False
    eng = Engine()
    run = eng.start(use_llm=True, tasks=["T1"], wait=True)
    assert eng.snapshot(run.id)["use_llm"] is False

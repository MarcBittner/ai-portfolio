import json

from orchestrator import llm
from orchestrator.engine import Engine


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
                        lambda *a, **k: gateway("fallback", 'latency', "Qwen 3B"))
    eng = Engine()
    run = eng.start(use_llm=True, tasks=["I1"], wait=True)
    triage = eng.snapshot(run.id)["tasks"][0]["stages"]["triage"]
    assert triage["tier"] == "fallback: Qwen 3B"
    assert triage["detail"].startswith("area=latency risk=low (model agrees")


def test_rules_win_when_the_model_disagrees(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: gateway("free", "queue"))
    eng = Engine()
    run = eng.start(use_llm=True, tasks=["I3"], wait=True)
    detail = eng.snapshot(run.id)["tasks"][0]["stages"]["triage"]["detail"]
    assert "area=deploy risk=high (model said queue; the rules disagree and win)" in detail


def test_garbage_model_output_falls_back_to_rules(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: gateway("fallback", "no idea"))
    eng = Engine()
    run = eng.start(use_llm=True, tasks=["I1"], wait=True)
    assert "model output rejected" in eng.snapshot(run.id)["tasks"][0]["stages"]["triage"]["detail"]


def test_offline_gateway_tier_is_treated_as_unavailable(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: gateway("offline", "canned"))
    eng = Engine()
    run = eng.start(use_llm=True, tasks=["I1"], wait=True)
    st = eng.snapshot(run.id)["tasks"][0]["stages"]["triage"]
    assert st["tier"] == "rules" and "unavailable" in st["detail"]


def test_model_budget_per_run(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    calls = []
    monkeypatch.setattr("urllib.request.urlopen",
                        lambda *a, **k: calls.append(1) or gateway("free", "latency"))
    eng = Engine()
    eng.start(use_llm=True, wait=True)
    assert len(calls) == 3


def test_no_gateway_means_rules_only(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert llm.configured() is False
    eng = Engine()
    run = eng.start(use_llm=True, tasks=["I1"], wait=True)
    assert eng.snapshot(run.id)["use_llm"] is False

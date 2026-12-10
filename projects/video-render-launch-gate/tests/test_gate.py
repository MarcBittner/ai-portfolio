import pytest

from rendergate import evaluate, llm
from rendergate.gate import judge_launch
from rendergate.pipeline import PLATFORMS, SCENARIOS, simulate


@pytest.mark.parametrize("scenario", list(SCENARIOS))
def test_shown_samples_give_expected_verdicts(scenario):
    verdicts = judge_launch(simulate(scenario))["platforms"]
    assert {p: verdicts[p]["verdict"] for p in PLATFORMS} == {p: evaluate.expected(scenario, p) for p in PLATFORMS}


def test_fallback_keeps_videos_arriving_during_gpu_shortage():
    web = simulate("gpu")["web"]["candidate"]
    assert web["fallback"] / web["n"] > 0.25
    assert web["delivered"] / web["n"] > 0.97


def test_ios_only_problem_does_not_block_other_platforms():
    assert judge_launch(simulate("ios"))["call"] == "Launch on Web, Android app, Public API; keep back iOS app"


def test_eval_gate_passes():
    assert evaluate.run()["passed"]


def test_model_reply_with_invented_number_is_rejected(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    monkeypatch.setattr(llm, "_gateway", lambda *_: ("Launch it, revenue is up 40 percent.", "free", "m"))
    out = llm.update(judge_launch(simulate("clean")))
    assert not out["from_model"] and "rejected" in out["label"]


def test_model_reply_that_flips_the_decision_is_rejected(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    monkeypatch.setattr(llm, "_gateway", lambda *_: ("We will launch everywhere today, the team is happy.", "free", "m"))
    assert not llm.update(judge_launch(simulate("unsafe")))["from_model"]


def test_good_model_reply_is_shown(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    monkeypatch.setattr(llm, "_gateway", lambda *_: ("We will launch everywhere: every platform passed every check.", "free", "m"))
    assert llm.update(judge_launch(simulate("clean")))["from_model"]

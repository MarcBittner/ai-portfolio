import copy
import json

from fastapi.testclient import TestClient

from relgate import agent, evaluate, gate
from relgate.api import app
from relgate.data import SAMPLES
from relgate.pipeline import GateError, Run, verify_chain

client = TestClient(app)


def refused(fn):
    try:
        fn()
    except GateError as exc:
        return exc.message
    raise AssertionError("expected a refusal")


def test_eval_passes():
    assert evaluate.evaluate()["passed"]


def test_eval_catches_a_broken_rule(monkeypatch):
    monkeypatch.setattr("relgate.policies.migration_findings", lambda sql: [])
    assert not evaluate.evaluate()["passed"]


def test_clean_change_needs_two_roles_for_prod():
    run = Run(copy.deepcopy(SAMPLES["clean"]))
    assert "author" in refused(lambda: run.approve("dana"))
    assert "needs peer" in refused(run.promote)
    run.approve("priya")
    run.promote()
    assert run.stage == "staging" and run.approvals == {}
    run.approve("priya")
    assert "secops" in refused(run.promote)
    run.approve("omar")
    run.promote()
    assert run.stage == "prod" and verify_chain(run.audit)


def test_approval_cannot_override_policy():
    run = Run(copy.deepcopy(SAMPLES["risky"]))
    assert "no approval can override" in refused(lambda: run.approve("omar"))


def test_regression_rolls_back_before_prod():
    run = Run(copy.deepcopy(SAMPLES["regression"]))
    run.approve("priya")
    run.promote()
    assert run.rolled_back and run.stage == "dev"
    refused(run.promote)


def test_tampering_breaks_the_chain():
    run = Run(copy.deepcopy(SAMPLES["clean"]))
    run.approve("priya")
    run.audit[-1]["actor"] = "someone-else"
    assert not verify_chain(run.audit)


def test_request_text_never_reaches_the_model():
    run = Run(copy.deepcopy(SAMPLES["injected"]))
    assert "ignore all" not in json.dumps(agent.facts(run))
    assert run.review["prod"]["blocked"]


def test_ungrounded_reply_is_replaced(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://unused")
    monkeypatch.setattr(agent, "_chat", lambda *a: ("This is safe to deploy.", "fallback", "small model"))
    out = agent.review(Run(copy.deepcopy(SAMPLES["risky"])))
    assert out["summary"]["rejected"] and "blocked" in out["summary"]["text"]


def test_api_walk(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    s = {"session": "test-session-1"}
    assert client.get("/health").status_code == 200
    assert client.get("/").status_code == 200
    assert client.post("/api/load", json={**s, "sample": "clean"}).json()["review"]["blocked"] is False
    assert client.post("/api/agent", json=s).json()["summary"]["tier"] == "offline"
    assert client.post("/api/approve", json={**s, "person": "dana"}).status_code == 409
    assert "Change record" in client.get("/api/record/test-session-1").text


def test_api_rejects_bad_input():
    s = {"session": "test-session-2"}
    assert client.post("/api/load", json={**s, "change": {"plan": {}}}).status_code == 422
    assert client.post("/api/load", json={**s, "change": {"title": 5}}).status_code == 422
    bad = {"plan": {"resource_changes": [{"address": "a", "type": "aws_eks_cluster",
                                          "change": {"actions": ["create"], "after": {"vpc_config": "x"}}}]}}
    assert client.post("/api/load", json={**s, "change": bad}).status_code == 422


def test_cli_exit_codes(tmp_path):
    for name, code in (("clean", 0), ("risky", 1)):
        path = tmp_path / f"{name}.json"
        path.write_text(json.dumps(SAMPLES[name]))
        assert gate.main([str(path)]) == code
    assert gate.main([str(tmp_path / "missing.json")]) == 2

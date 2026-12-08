import json

import pytest
from fastapi.testclient import TestClient

from rehydrate import cfn, evaluate, guard, intake, llm, rollout
from rehydrate.api import app
from rehydrate.diagnose import SAMPLES, diagnose
from rehydrate.spec import FleetSpec, validate

client = TestClient(app)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


@pytest.mark.parametrize("spec", [FleetSpec(), FleetSpec(role="batch", min_size=3, max_size=3, port=8443, windows="2019")])
def test_template_passes_cfn_lint_and_guardrails(spec):
    from cfnlint.api import lint

    doc = cfn.template(spec)
    assert [str(m) for m in lint(json.dumps(doc), regions=["us-east-1"])] == []
    assert guard.check(doc) == []


def test_guardrails_catch_the_hand_built_template():
    assert {f["rule"] for f in guard.check(guard.HAND_BUILT)} == {f"G{i}" for i in range(1, 9)}


def test_spec_bounds_hostile_values():
    spec, notes = validate({"min_size": 500, "instance_type": "p5.48xlarge", "name": "'; rm -rf /", "max_size": 1})
    assert (spec.min_size, spec.instance_type, spec.name, spec.max_size) == (2, "m6i.xlarge", "rm-rf", 2)
    assert len(notes) >= 3


def test_failed_canary_cannot_be_approved():
    assert rollout.rehydrate(FleetSpec(), "sysprep", approved=True)["state"] == "blocked"
    assert rollout.rehydrate(FleetSpec(), "good", approved=False)["state"] == "waiting-approval"
    assert rollout.rehydrate(FleetSpec(), "good", approved=True)["state"] == "rehydrated"


def test_model_proposal_needs_allowed_cause_and_real_line():
    s = SAMPLES["novel-wording"]
    good = diagnose(s["ticket"], s["lines"], lambda *_: ("dns | L1", "fallback", "small model"))
    assert (good["status"], good["cause"], good["cites"]) == ("hypothesis", "dns", ["L1"])
    for reply in ("dns | L9", "unknown", "gremlins | L1", "dns or network-path | L1"):
        assert diagnose(s["ticket"], s["lines"], lambda *_, r=reply: (r, "fallback", "x"))["status"] == "abstain"


def test_model_may_not_invent_numbers(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    monkeypatch.setattr(llm, "intake", lambda *_: ('{"min_size": 12, "role": "web", "name": "portal"}', "fallback", "x"))
    out = intake.read("An internal portal for analysts", True)
    assert out["spec"]["min_size"] == 2
    assert out["spec"]["name"] == "portal"
    assert out["sources"]["name"] == "model"


def test_eval_gate():
    assert evaluate.run()["gate"]


def test_api():
    assert client.get("/health").json()["status"] == "ok"
    assert "rehydrate" in client.get("/").text
    built = client.post("/api/build", json={"spec": {"name": "quant-batch"}}).json()
    assert built["findings"] == [] and "cfn-lint" in built["artifacts"]["jenkinsfile"]
    assert client.post("/api/guard", json={"text": "not json"}).status_code == 422
    assert client.post("/api/guard", json={"text": '{"Resources": {"a": 1}}'}).json()["findings"][0]["rule"] == "G0"
    assert client.post("/api/rehydrate", json={"candidate": "nope"}).status_code == 404

import json

import pytest
from fastapi.testclient import TestClient

from demoenv import assist, env, evals, release
from demoenv.api import app

client = TestClient(app)


def req(**kw):
    base = dict(user="Priya", purpose="customer-call", scenarios=("shared-nodes",), hours=3)
    return env.Request(**{**base, **kw})


def rules(p):
    return {f["rule"] for f in p["findings"]}


def test_a_normal_request_is_allowed_and_isolated():
    p = env.plan(req())
    assert p["allowed"] and p["cost"] == 1.8
    assert "default-deny" in p["manifests"] and 'name: "demo-priya-shared-nodes-{{scenario}}"' in p["manifests"]


def test_expiry_cap_and_gpu_approval():
    assert "expiry" in rules(env.plan(req(purpose="interview", hours=12)))
    assert "cost-cap" in rules(env.plan(req(scenarios=("gpu-inference",), hours=8, gpu_approver="Lee")))
    assert "gpu-approval" in rules(env.plan(req(scenarios=("gpu-inference",))))
    assert "gpu-approval" in rules(env.plan(req(scenarios=("gpu-inference",), gpu_approver="priya")))
    assert env.plan(req(scenarios=("gpu-inference",), gpu_approver="Lee"))["allowed"]


def test_safe_hours_always_passes_expiry_and_cap():
    p = env.plan(req(scenarios=("gpu-inference",), hours=48, gpu_approver="Lee"))
    assert not rules(env.plan(req(scenarios=("gpu-inference",), hours=p["safe_hours"], gpu_approver="Lee")))


def test_per_user_limit_and_expiry_teardown():
    fleet = env.Fleet()
    fleet.create(req())
    fleet.create(req(hours=8))
    with pytest.raises(env.EnvError):
        fleet.create(req())
    fleet.advance(4)
    assert [e["hours_left"] for e in fleet.state()["envs"]] == [4]
    fleet.advance(4)
    assert not fleet.state()["envs"] and "0 left behind" in fleet.log[0]


def test_unknown_scenario_is_refused():
    with pytest.raises(env.EnvError):
        env.plan(req(scenarios=("made-up",)))


def test_release_flags_only_affected_scenarios():
    status = {r["id"]: r["status"] for r in release.readiness()}
    assert {k for k, v in status.items() if v == "breaks"} == {"auto-nodes", "runtime-isolation", "bare-metal", "gitops-golden-path"}
    assert {r["status"] for r in release.readiness(set(status))} == {"fixed", "ready"}


def test_contribution_gate():
    assert release.review(release.PULL_REQUESTS["good"])["mergeable"]
    bad = release.review(release.PULL_REQUESTS["bad"])
    assert not bad["mergeable"] and sum(not c["ok"] for c in bad["checks"]) >= 5


def test_eval_gate():
    out = evals.run()
    assert out["gate"], out["rows"]


def test_model_cannot_invent_a_scenario_or_a_number(monkeypatch):
    reply = json.dumps({"scenarios": ["time-travel", "auto-nodes"], "opening": "Save 90 percent today."})
    monkeypatch.setattr(assist, "_chat", lambda *_: (reply, "test model"))
    d = assist.prepare("GPUs are idle")
    assert d["scenarios"] == ["gpu-inference", "auto-nodes"] and d["dropped"] == ["time-travel"]
    assert d["source"] == "rules" and "90" not in d["opening"]


def test_unrelated_notes_abstain():
    assert not assist.prepare("Can you send the invoice again", use_model=False)["matched"]


def test_api_round_trip():
    body = {"session": "t", "user": "Sam", "purpose": "practice", "scenarios": ["shared-nodes"], "hours": 2}
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/").status_code == 200
    assert client.post("/api/plan", json=body).json()["allowed"]
    assert client.post("/api/create", json=body).json()["envs"]
    assert client.post("/api/plan", json={**body, "purpose": "x"}).status_code == 400
    assert client.get("/api/eval").json()["total"] == len(evals.CASES)

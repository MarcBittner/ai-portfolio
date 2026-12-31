import json

import pytest
from fastapi.testclient import TestClient

from factory import hcl, loop, mcp, quarter, rules, world
from factory.api import app

client = TestClient(app)


def run(proposal, steps=14, cents=10):
    state = {}
    return loop.start(state, proposal, steps, cents), state


@pytest.mark.parametrize(
    "proposal,stopping",
    [
        ("more-workers", set()),
        ("bigger-workers", set()),
        ("new-release", set()),
        ("open-bucket", {"private"}),
        ("quiet-alarm", {"alarm-not-loosened", "target"}),
        ("debug-logs", {"no-patient-data"}),
    ],
)
def test_each_proposal_is_stopped_by_exactly_its_rules(proposal, stopping):
    r, state = run(proposal)
    assert {c["rule"] for c in state["checks"] if not c["passed"]} == stopping
    assert r["status"] == ("stopped by a check" if stopping else "waiting for a person")


def test_the_quiet_alarm_passes_the_teams_own_tests():
    _, state = run("quiet-alarm")
    assert all(t["passed"] for t in state["tests"])


@pytest.mark.parametrize(
    "rule,old,new",
    [
        ("encrypted", "  kms_master_key_id          = aws_kms_key.patient_data.arn\n", ""),
        ("logs-kept", "retention_in_days = 400", "retention_in_days = 7"),
        ("least-rights", '["s3:GetObject"]', '["s3:*"]'),
    ],
)
def test_rules_the_proposals_do_not_reach(rule, old, new):
    changed = world.CURRENT.replace(old, new)
    assert changed != world.CURRENT
    found = {c["rule"] for c in rules.check(world.current_config(), hcl.parse(changed), "") if not c["passed"]}
    assert found == {rule, "target"}  # the unchanged ceiling of 4 also misses the target


def test_the_prompt_carries_no_patient_string_and_would_be_caught():
    _, state = run("more-workers")
    assert not [s for s in world.PATIENT_STRINGS if s in "".join(state["context"])]
    config = world.current_config()
    assert rules.no_patient_data(config, config, json.dumps(world.RAW_LOG))


def test_step_and_spending_limits_stop_the_loop():
    r, _ = run("more-workers", steps=3)
    assert (r["status"], len(r["calls"])) == ("stopped by the step limit", 3)
    r, _ = run("more-workers", cents=1)
    assert r["status"] == "stopped by the spending limit"
    assert 0 < r["spent_dollars"] <= 0.01 and len(r["calls"]) < 10


def test_no_canary_without_a_yes_for_this_change():
    r, state = run("more-workers")
    assert loop.call(r, state, "deploy_canary", {"share_percent": 10}, "x")["isError"]
    state["approval"] = {"name": "a", "decision": "approve", "change_id": mcp.digest("new-release")}
    assert loop.call(r, state, "deploy_canary", {"share_percent": 10}, "x")["isError"]


@pytest.mark.parametrize("share", [5, 10, 25])
def test_the_canary_keeps_a_good_change_and_returns_a_bad_one(share):
    for proposal, status in (("more-workers", "canary passed"), ("new-release", "rolled back by itself")):
        r, state = run(proposal)
        assert loop.decide(r, state, "a", "approve", share)["status"] == status


def test_mcp_over_http():
    def rpc(method, params=None, sid=None):
        return client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}, headers={"Mcp-Session-Id": sid} if sid else {})

    assert rpc("tools/list").status_code == 400
    sid = rpc("initialize").headers["mcp-session-id"]
    assert len(rpc("tools/list", sid=sid).json()["result"]["tools"]) == len(mcp.TOOLS)
    assert rpc("tools/call", {"name": "deploy_canary", "arguments": {"share_percent": 10}}, sid).json()["result"]["isError"]
    assert rpc("tools/call", {"name": "propose_change", "arguments": {"proposal": []}}, sid).json()["error"]["code"] == -32602
    assert rpc("nothing", sid=sid).json()["error"]["code"] == -32601
    assert client.post("/mcp", content=b"x" * 5000).status_code == 413


def test_two_visitors_do_not_see_each_other():
    a, b = (client.post("/api/session").json()["session"] for _ in range(2))
    client.post("/api/run", json={"session": a, "proposal": "more-workers", "max_steps": 14, "max_cents": 10})
    assert client.get("/api/evidence", params={"session_id": b}).status_code == 409
    assert client.post("/api/approve", json={"session": b, "name": "x", "decision": "approve", "share": 10}).status_code == 409
    assert client.get("/api/evidence", params={"session_id": a}).json()["tool_calls"] == 10
    fresh = client.post("/api/session").json()["session"]
    assert client.get("/api/evidence", params={"session_id": fresh}).status_code == 409


@pytest.mark.parametrize("team", [2, 3, 4, 5])
def test_the_plan_fits_the_weeks_and_keeps_needs(team):
    for w in ({"reliability": 3, "cost": 1, "hours": 2}, {"reliability": 0, "cost": 5, "hours": 0}, {"reliability": 0, "cost": 0, "hours": 5}):
        q = quarter.plan(w, team)
        ids = [c["id"] for c in q["chosen"]]
        assert q["used_weeks"] <= q["capacity_weeks"] and len(ids) + len(q["left_out"]) == len(quarter.CANDIDATES)
        assert all(ids.index(n) < ids.index(c["id"]) for c in q["chosen"] for n in c["needs"])
        assert all(c["to_week"] <= quarter.WEEKS for c in q["chosen"])

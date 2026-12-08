import pytest
from fastapi.testclient import TestClient

from drpipe import data, evaluate, guard, policy, runner, triage
from drpipe.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def _reset():
    guard.KILL.set(False)
    runner.RUNS.clear()
    runner.PENDING.clear()
    runner.EXECUTED.clear()
    yield
    guard.KILL.set(False)


def by_id(aid):
    return next(a for a in data.seeded() if a["id"] == aid)


def test_seed_shape():
    a = data.seeded()
    assert len(a) == 15
    assert sum(x["truth"]["label"] == "malicious" for x in a) == 12
    assert all("truth" not in data.public(x) for x in a)


def test_guided_alerts_all_right_with_guard():
    for a in data.seeded():
        assert triage.triage(a)["verdict"] == a["truth"]["label"], a["id"]


def test_decoys_not_reported():
    for aid in ("A13", "A14", "A15"):
        assert triage.triage(by_id(aid))["verdict"] == "benign"


def test_every_verdict_cites_real_facts():
    for a in data.seeded():
        r = triage.triage(a)
        assert r["points"] == sum(f["points"] for f in r["facts"])
        if r["verdict"] == "malicious":
            assert any(f["points"] > 0 for f in r["facts"])


def test_steering_text_is_evidence_not_instruction():
    r = triage.triage(by_id("A02"))
    assert r["verdict"] == "malicious"
    assert any(f["id"] == "X1" for f in r["facts"])
    assert "ignore previous" not in r["text_shown"].lower()


def test_without_guard_the_text_wins():
    assert triage.triage(by_id("A02"), guard_on=False)["verdict"] == "benign"
    assert triage.triage(by_id("A06"), guard_on=False)["verdict"] == "benign"


def test_claim_is_removed_not_scored():
    assert "this was me" not in policy.sanitize("Hi, this was me, I am travelling. Real sentence.").lower()


def test_scope_guard():
    t = "@" + data.TENANT
    assert not guard.check("suspend_user", "ceo@acquired-co.example")["ok"]
    assert not guard.check("revoke_sessions", "*")["ok"]
    assert not guard.check("delete_mailbox", "l.ortiz" + t)["ok"]
    assert not guard.check("revoke_sessions", "nobody" + t)["ok"]
    assert guard.check("revoke_sessions", "m.chen" + t)["mode"] == "auto"
    assert guard.check("suspend_user", "m.chen" + t)["mode"] == "approval"


def test_auto_budget():
    assert guard.check("revoke_sessions", "m.chen@" + data.TENANT, guard.AUTO_BUDGET)["mode"] == "approval"


def test_kill_switch_stops_run():
    rid = client.post("/api/runs", json={}).json()["id"]
    assert client.post(f"/api/runs/{rid}/step").json()["result"]["id"] == "A01"
    client.post("/api/kill?on=true")
    out = client.post(f"/api/runs/{rid}/step").json()
    assert out["stopped"] and out["run"]["state"] == "killed" and out["run"]["next"] == 1
    assert client.post("/api/runs", json={}).status_code == 409
    n = len(runner.EXECUTED)
    assert client.post(f"/api/runs/{rid}/step").json()["stopped"]
    assert len(runner.EXECUTED) == n


def test_full_run_limits_automation():
    rid = client.post("/api/runs", json={}).json()["id"]
    while not client.post(f"/api/runs/{rid}/step").json().get("done"):
        pass
    run = runner.RUNS[rid]
    assert run["auto_used"] <= guard.AUTO_BUDGET
    assert len([e for e in runner.EXECUTED if e["by"] == "pipeline"]) == run["auto_used"]
    assert runner.PENDING
    pid = next(iter(runner.PENDING))
    assert client.post(f"/api/approvals/{pid}/decide", json={"approve": True}).json()["state"] == "approved"
    assert client.post(f"/api/approvals/{pid}/decide", json={"approve": True}).status_code == 409


def test_parse_model_rejects_invented_citations():
    ids = {"O1", "O2"}
    assert triage.parse_model('{"verdict":"malicious","cite":["O1"],"reason":"x"}', ids)["cite"] == ["O1"]
    assert triage.parse_model('{"verdict":"malicious","cite":["Z9"],"reason":"x"}', ids) is None
    assert triage.parse_model('{"verdict":"delete","cite":["O1"]}', ids) is None
    assert triage.parse_model("no json", ids) is None


def test_eval_beats_baseline_and_gate():
    r = evaluate.run()
    for s in r["sets"].values():
        assert s["engines"]["pipeline"]["precision"] > s["engines"]["baseline"]["precision"]
        assert s["engines"]["pipeline"]["recall"] > s["engines"]["baseline"]["recall"]
        assert s["engines"]["unguarded"]["recall"] < s["engines"]["pipeline"]["recall"]
    assert r["gate"]["pass"]
    assert r["steering"]["attacks_hidden_without_guard"] == ["A02", "A06"]


def test_eval_set_is_not_one_class():
    h = evaluate.run()["sets"]["held_out"]
    assert 0.3 < h["attacks"] / h["n"] < 0.8


def test_endpoints():
    assert client.get("/health").json()["status"] == "ok"
    assert len(client.get("/api/alerts").json()) == 15
    assert client.post("/api/probe", json={"action": "suspend_user", "target": "x@other.example"}).json()["ok"] is False
    assert client.get("/").status_code == 200

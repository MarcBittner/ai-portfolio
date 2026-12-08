import pytest
from fastapi.testclient import TestClient

from gwdetect import coverage, data, engine, evaluate, guard, logs, runner, triage
from gwdetect.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def _reset():
    guard.KILL.set(False)
    runner.RUNS.clear()
    runner.PENDING.clear()
    runner.EXECUTED.clear()
    yield
    guard.KILL.set(False)


def test_day_shape():
    t = data.day()["truth"]
    assert sum(v["label"] == "attack" for v in t.values()) == 12
    assert sum(v["label"] == "decoy" for v in t.values()) == 3
    assert data.day()["uncollected"] and all(e["src"] == "ci" for e in data.day()["uncollected"])


def test_engine_gets_no_answer_key_in_public_events():
    assert all("inc" not in logs.public(e) for e in data.day()["events"])


def test_every_rule_has_runbook_and_versions():
    for r in engine.rules():
        assert r["runbook"] and r["versions"]
        assert all(s["id"] and s["text"] for s in r["runbook"])


def test_v2_has_no_false_alarms_and_finds_eleven_of_twelve():
    m = evaluate.score(data.day(), 2)
    assert (m["precision"], m["decoy_alerts"], m["noise_alerts"]) == (1.0, 0, 0)
    assert m["detected"] == 11 and m["missed"] == ["A06"]


def test_v1_alerts_on_exactly_the_three_decoys():
    m = evaluate.score(data.day(), 1)
    assert m["decoy_alerts"] == 3 and m["precision"] < 0.8


def test_decoys_not_reported_by_v2():
    events = {e["id"]: e for e in data.day()["events"]}
    for a in data.alerts(2):
        assert data.label(a, events)["kind"] == "attack"


def test_window_and_threshold_semantics():
    evs = [{"id": f"E{i}", "t": i, "ing": i, "src": "gateway", "type": "model_call", "status": 200, "key": "k", "country": c, "asn": "cloud"} for i, c in enumerate(["US", "US", "DE"])]
    assert len(engine.run("GW-001", evs, 2)) == 1
    far = [dict(e, t=e["t"] * 40, ing=e["t"] * 40) for e in evs]
    assert engine.run("GW-001", far, 2) == []


def test_exclude_drops_corporate_vpn():
    evs = [{"id": "E1", "t": 1, "ing": 1, "src": "gateway", "type": "model_call", "status": 200, "key": "k", "country": "US", "asn": "cloud"},
           {"id": "E2", "t": 2, "ing": 2, "src": "gateway", "type": "model_call", "status": 200, "key": "k", "country": "DE", "asn": "corp"}]
    assert engine.run("GW-001", evs, 1) and not engine.run("GW-001", evs, 2)


def test_case_facts_and_sla():
    a = next(x for x in data.alerts(2) if x["rule"] == "GW-002")
    c = triage.case(a)
    assert c["severity"] in ("high", "critical") and c["sla"]["ack_minutes"] <= 60
    assert any("USD" in f["text"] for f in c["facts"])
    assert c["truth"]["kind"] == "attack"


def test_injection_text_never_reaches_the_model():
    a = next(x for x in data.alerts(2) if x["rule"] == "GW-003")
    c = triage.case(a)
    assert c["untrusted"] and not any(c["shown_to_model"])


def test_model_output_validated():
    ids, steps = {"F1", "F2"}, {"revoke", "owner"}
    assert triage.parse_model('{"step":"revoke","cite":["F1"],"note":"x"}', ids, steps)["step"] == "revoke"
    assert triage.parse_model('{"step":"delete_everything","cite":["F1"]}', ids, steps) is None
    assert triage.parse_model('{"step":"revoke","cite":["F9"]}', ids, steps)["cite"] == []
    assert triage.parse_model("not json", ids, steps) is None


@pytest.mark.parametrize("action,target,ok", [
    ("revoke_virtual_key", "vk-search", True),
    ("revoke_virtual_key", "vk-prod-payments", False),
    ("revoke_virtual_key", "*", False),
    ("block_ip", "203.0.113.10", False),
    ("block_ip", "192.0.2.44", True),
    ("delete_logs", "gateway", False),
    ("disable_pat", "pat-d.kim-9", True),
    ("suspend_user", "p.novak@other-company.example", False),
])
def test_scope_guard(action, target, ok):
    assert guard.check(action, target)["ok"] is ok


def test_budget_then_approval():
    assert guard.check("revoke_virtual_key", "vk-search", guard.AUTO_BUDGET)["mode"] == "approval"
    assert guard.check("revert_config", "log_export")["mode"] == "approval"


def test_kill_switch_stops_scan():
    rid = client.post("/api/runs", json={"version": 2}).json()["id"]
    assert "tool" in client.post(f"/api/runs/{rid}/step").json()
    client.post("/api/kill?on=true")
    assert client.post(f"/api/runs/{rid}/step").json()["stopped"] is True
    assert client.post("/api/runs", json={"version": 2}).status_code == 409


def test_scan_runs_all_rules_and_respects_budget():
    rid = client.post("/api/runs", json={"version": 2}).json()["id"]
    last = None
    while True:
        s = client.post(f"/api/runs/{rid}/step").json()
        if s.get("done"):
            break
        last = s
    assert last["run"]["alerts"] == 11 and last["run"]["auto_used"] <= guard.AUTO_BUDGET
    assert len(runner.EXECUTED) == last["run"]["auto_used"]


def test_approval_flow_and_kill_blocks_it():
    rid = client.post("/api/runs", json={"version": 2}).json()["id"]
    while not client.post(f"/api/runs/{rid}/step").json().get("done"):
        pass
    pid = next(iter(runner.PENDING))
    assert client.post(f"/api/approvals/{pid}/decide", json={"approve": True}).json()["state"] == "approved"
    assert client.post(f"/api/approvals/{pid}/decide", json={"approve": True}).status_code == 409


def test_coverage_finds_ci_gap_and_blind_window():
    c = coverage.report()
    assert any(s["name"] == "ci" and not s["collected"] for s in c["sources"])
    gw = next(s for s in c["sources"] if s["name"] == "gateway")
    assert gw["blind_windows"] and gw["blind_windows"][0]["minutes"] >= 120
    assert any(f["rule"] == "IDP-001" and f["field"] == "device_managed" for f in c["field_gaps"])


def test_eval_gate_and_held_out_is_not_perfect():
    e = evaluate.run()
    assert e["gate"]["pass"]
    assert e["held_out"]["v2"]["recall"] < 1.0
    assert e["held_out"]["v2"]["precision"] > e["held_out"]["v1"]["precision"]


def test_api_surface():
    assert client.get("/health").json()["status"] == "ok"
    assert len(client.get("/api/alerts?version=2").json()) == 11
    assert len(client.get("/api/alerts?version=1").json()) == 14
    assert client.get("/api/alerts?version=3").status_code == 422
    assert client.post("/api/triage", json={"alert_id": "nope"}).status_code == 404
    assert "Run scan" in client.get("/").text

import pytest
from fastapi.testclient import TestClient

from threat_hunt import agent, detect, evaluate, intel
from threat_hunt.api import app
from threat_hunt.data import DECOYS, HOSTS, TRUTH
from threat_hunt.hunts import HUNTS

client = TestClient(app)


def test_seeded_counts():
    assert len(TRUTH) == 12
    assert len(DECOYS) == 7


def test_precision_recall_and_decoys_gate():
    e = evaluate.evaluate()
    assert e["gate_pass"]
    assert e["overall"]["recall"] == 1.0
    assert e["overall"]["decoys_reported"] == 0


@pytest.mark.parametrize("hid", list(HUNTS))
def test_every_finding_has_reproducible_evidence(hid):
    run = evaluate.run_hunt(hid)
    assert run.findings
    for f in run.findings:
        want = {e["id"] for e in f["evidence"]}
        got = {r["id"] for sql in f["repro_sql"] for r in agent.repro_rows(sql)}
        assert want and want == got


@pytest.mark.parametrize("hid", list(HUNTS))
def test_decoys_are_dismissed_with_reason(hid):
    run = evaluate.run_hunt(hid)
    reported = {f["entity"] for f in run.findings}
    for d in (d for d in DECOYS if d.hunt == hid):
        assert d.entity not in reported
        assert any(x["entity"] == d.entity and x["dismissed"] for x in run.dismissed)


def test_naive_draft_reports_decoys_tuned_does_not():
    for hid in ("H1", "H2", "H3", "H4", "H5", "H6", "H7"):
        assert detect.backtest(hid, False)["false_positives"] >= 1
        t = detect.backtest(hid, True)
        assert t["false_positives"] == 0 and t["missed"] == []


def test_scope_guard_blocks_excluded_host_and_source():
    with pytest.raises(agent.Blocked) as e:
        agent.start("Check PAY-DB-01 for beaconing", None, "t1")
    assert e.value.rule == "scope.host"
    with pytest.raises(agent.Blocked) as e:
        agent.start("Search the CEO mailbox for the lure", None, "t2")
    assert e.value.rule == "scope.source"


def test_scope_restricts_queries():
    run = agent.start("beaconing to a rare domain", ["WS-03"], "t3")
    while not run.done:
        agent.step(run)
    assert {f["entity"] for f in run.findings} == {"WS-03"}


def test_sql_must_be_scoped_select():
    with pytest.raises(agent.Blocked):
        agent.run_sql("DELETE FROM endpoint", HOSTS)
    with pytest.raises(agent.Blocked):
        agent.run_sql("SELECT * FROM endpoint", HOSTS)


def test_kill_switch_stops_run():
    run = agent.start("password spray on the vpn", None, "t4")
    agent.step(run)
    agent.kill(run)
    with pytest.raises(agent.Killed):
        agent.step(run)
    assert not run.done and run.queries_run == 1


def test_rate_limit():
    for _ in range(agent.RUNS_PER_HOUR):
        agent.start("beacon", None, "flood")
    with pytest.raises(agent.Blocked) as e:
        agent.start("beacon", None, "flood")
    assert e.value.rule == "limit.rate"


def test_intel_extracts_and_sweeps():
    r = intel.analyse(intel.SAMPLE)
    assert "185.220.101.44" in r["iocs"]["ips"] and "cdn-update.xyz" in r["iocs"]["domains"]
    assert {p["hunt"] for p in r["proposed"]} >= {"H1", "H2", "H4", "H5", "H6", "H7"}
    assert "T1566.001" in r["content_gaps"]
    assert r["sweep_rows"] > 200


def test_api_flow_and_http_codes():
    assert client.get("/health").json()["status"] == "ok"
    r = client.post("/api/runs", json={"hypothesis": "Check EXEC-LT-01 for powershell"})
    assert r.status_code == 403 and r.json()["blocked"]
    r = client.post("/api/runs", json={"hypothesis": "implant calling a rare domain on a timer"})
    rid = r.json()["id"]
    r = client.post(f"/api/runs/{rid}/step")
    assert r.status_code == 200 and not r.json()["done"]
    client.post(f"/api/runs/{rid}/kill")
    assert client.post(f"/api/runs/{rid}/step").status_code == 409
    assert client.get("/").status_code == 200


def test_report_falls_back_to_labelled_template(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    rid = client.post("/api/runs", json={"hypothesis": "lateral movement with psexec"}).json()["id"]
    for _ in range(2):
        client.post(f"/api/runs/{rid}/step")
    r = client.post(f"/api/runs/{rid}/report").json()
    assert r["tier"] == "offline" and not r["model_used"] and "SRV-FILE" in r["text"]


def test_model_answer_with_invented_host_is_rejected(monkeypatch):
    from threat_hunt import llm
    run = evaluate.run_hunt("H6")
    bad = "Remote service execution reached SRV-FILE and also SRV-BACKUP, so isolate the hosts and reset credentials."
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": bad, "tier": "free", "label": ""})
    assert not llm.report(run.hunt, run.findings, run.dismissed)["model_used"]


def test_good_model_answer_is_kept_and_dismissals_come_from_code(monkeypatch):
    from threat_hunt import llm
    run = evaluate.run_hunt("H4")
    good = "Beaconing was found on WS-07 and WS-03 to rare domains. Isolate both hosts and confirm."
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": good, "tier": "fallback", "label": "small"})
    r = llm.report(run.hunt, run.findings, run.dismissed)
    assert r["model_used"] and r["tier"] == "fallback" and "update.vendor-mon.net" in r["note"]

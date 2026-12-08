from fastapi.testclient import TestClient

from pitrdesk import catalog, evaluate, narrate, planner, policy
from pitrdesk.api import app


def _plan(sid, seed=0):
    cat = catalog.build(sid, seed)
    return cat, planner.plan(cat, catalog.SCENARIOS[sid].rto_min)


def test_clean_full_recovery():
    cat, p = _plan("clean")
    assert p["verdict"] == "full" and p["until"] == cat.target
    assert p["backup"] == cat.backups[-1]["id"] and p["rto_ok"]
    assert "--type=time" in p["commands"][2] and p["backup"] in p["commands"][2]


def test_wal_gap_stops_before_gap():
    cat, p = _plan("wal-gap")
    assert p["verdict"] == "partial"
    assert p["until"] == cat.seg_time(cat.missing[0])
    assert any("missing" in f["text"] for f in p["findings"])


def test_failed_backup_falls_back_and_breaches_rto():
    cat, p = _plan("failed-backup")
    assert p["backup"] == cat.backups[-2]["id"] and p["verdict"] == "full"
    assert p["rto_ok"] is False


def test_retention_impossible():
    _, p = _plan("retention")
    assert p["verdict"] == "impossible" and p["commands"] == []


def test_archiver_stalled_tail_loss():
    cat, p = _plan("archiver-stalled")
    assert p["until"] == cat.seg_time(cat.last_seq + 1) and p["loss_s"] > 0


def test_policy_proposal_meets_objectives():
    s = policy.rules_proposal(2400, 300, 240)
    e = policy.evaluate(2400, s, 300, 240)
    assert e["rpo_ok"] and e["rto_ok"]
    assert policy.rules_proposal(100000, 30, 10) is None


def test_policy_validate_rejects_off_grid():
    ok = {"archive_timeout_s": 60, "backup_interval_h": 24, "restore_jobs": 8}
    assert policy.validate({**ok, "archive_timeout_s": 7})[0] is None
    assert policy.validate({**ok, "restore_jobs": True})[0] is None
    assert policy.validate([1])[0] is None
    assert policy.validate(ok)[0] == ok


def test_model_summary_rejected_without_citation(monkeypatch):
    _, p = _plan("clean")
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(narrate.llm, "chat", lambda *a, **k: {
        "text": "All good, restore whenever.", "tier": "fallback", "model": "m", "label": "fb"})
    out = narrate.summary(p, "x", "v")
    assert out["source"] == "rules" and "rejected" in out["note"]


def test_model_settings_rejected_when_they_miss(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(narrate.llm, "chat", lambda *a, **k: {
        "text": '{"archive_timeout_s": 3600, "backup_interval_h": 168, "restore_jobs": 1}',
        "tier": "fallback", "model": "m", "label": "fb"})
    out = narrate.propose_settings(2400, 300, 240, policy.DEFAULT, "v")
    assert out["source"] == "rules" and "rejected" in out["note"]
    assert policy.evaluate(2400, out["settings"], 300, 240)["rto_ok"]


def test_eval_gate_passes():
    assert evaluate.run()["gate"] == "pass"


def test_api_flow():
    c = TestClient(app)
    assert c.get("/health").json()["status"] == "ok"
    r = c.post("/api/plan", json={"scenario": "wal-gap"}).json()
    assert r["plan"]["verdict"] == "partial" and r["summary"]["source"] == "rules"
    assert c.post("/api/summary", json={"scenario": "wal-gap"}).json()["source"] == "rules"
    pol = c.post("/api/policy", json={"scenario": "big-db"}).json()
    assert pol["current_eval"]["rto_ok"] is False and pol["after_eval"]["rto_ok"]
    ok = c.post("/api/approve", json={"scenario": "clean", "kind": "restore-drill"})
    assert ok.status_code == 200
    assert c.post("/api/approve", json={"scenario": "clean", "kind": "drop"}).status_code == 422
    assert c.post("/api/plan", json={"scenario": "nope"}).status_code == 404
    assert len(c.get("/api/audit").json()) >= 1
    assert c.get("/").status_code == 200

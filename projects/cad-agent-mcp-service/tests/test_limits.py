"""The memory one visitor can make the service hold is bounded."""

import json

import pytest

from cad_agent import api, audit, redteam, sandbox, service, tools
from cad_agent.audit import AuditLog
from cad_agent.service import MAX_JOBS, MAX_WAITING, Service

AGENT = {"authorization": "Bearer demo-agent"}


def test_a_string_that_is_too_long_is_refused_before_it_is_kept(client):
    long = "x" * (tools.MAX_TEXT + 1)
    before = len(api.svc.jobs)
    job = {"tool": "run_cad_script", "args": {"code": long}}
    r = client.post("/api/jobs", headers=AGENT, json=job).json()
    assert r["status"] == "rejected" and "over 64000 characters" in r["error"]
    assert len(api.svc.jobs) == before
    assert tools.validate("run_cad_script", {"code": long[1:]}) is None


@pytest.mark.parametrize("path", ["/mcp", "/api/jobs", "/api/design"])
@pytest.mark.parametrize("chunked", [False, True])
def test_a_large_request_is_refused(client, path, chunked):
    body = b" " * (api.MAX_BODY + 1)
    parts = (body[i:i + 60000] for i in range(0, len(body), 60000))
    r = client.post(path, content=parts if chunked else body)
    assert r.status_code == 413
    ping = b'{"jsonrpc": "2.0", "id": 1, "method": "ping"}'
    fits = ping + b" " * (api.MAX_BODY - len(ping))
    assert client.post("/mcp", content=fits).json()["result"] == {}


@pytest.fixture
def idle(monkeypatch):
    """A service whose workers never start, so that jobs stay queued."""
    monkeypatch.setattr(service, "WORKERS", 0)
    return Service(AuditLog(":memory:"))


def test_new_tokens_do_not_get_past_the_cap_on_waiting_jobs(idle):
    got = []
    for i in range(MAX_WAITING + 3):
        _, p = idle.tokens.issue(f"visitor{i}", ["script:run"])
        got.append(idle.submit(p, "run_cad_script", {"code": "x = 1"}))
    assert [r["status"] for r in got] == ["queued"] * MAX_WAITING + ["rejected"] * 3
    assert got[-1]["control"] == "busy" and "busy" in got[-1]["error"]


def test_only_the_last_jobs_are_kept(idle):
    p = idle.tokens.resolve("Bearer demo-agent")
    for _ in range(MAX_JOBS + 5):
        job = idle.submit(p, "run_cad_script", {"code": "x = 1"})
        idle.jobs[job["id"]]["status"] = "done"
    assert len(idle.jobs) == MAX_JOBS == 60


def test_the_list_of_denials_is_cut():
    many = {"status": "ok", "result": 1, "denied": [{"event": "e" * 500, "arg": "a" * 500}] * 90}
    got = sandbox._checked(many)["denied"]
    assert len(got) == 20 and got[0] == {"event": "e" * 120, "arg": "a" * 120}


def test_old_audit_records_go_and_the_chain_still_checks(monkeypatch):
    monkeypatch.setattr(audit, "MAX_ROWS", 50)
    log = AuditLog(":memory:")
    for i in range(130):
        log.append("a", "x", "ok", {"i": i})
    got = log.verify()
    assert got["ok"] and got["records"] == log.count() == 50
    assert [r["detail"]["i"] for r in log.rows(1000)] == list(range(129, 79, -1))
    assert "append-only" in log.raw_rewrite(130, "{}")
    with pytest.raises(audit.sqlite3.DatabaseError, match="append-only"):
        log.db.execute("DELETE FROM audit WHERE seq = 81")
    log.db.execute("DROP TRIGGER audit_no_delete")
    log.db.execute("DELETE FROM audit WHERE seq = 81")
    assert log.verify() == {"ok": False, "records": 49, "first_bad_seq": 82}


def test_the_red_team_gate_holds_after_old_records_went(monkeypatch):
    monkeypatch.setattr(audit, "MAX_ROWS", 5)
    svc = Service(AuditLog(":memory:"))
    for _ in range(10):
        svc.audit.append("a", "x", "ok", {})
    assert redteam.run(svc)["gate"] == "PASS"


def test_one_audit_record_stays_small():
    log = AuditLog(":memory:")
    log.append("a", "tool:" + "x" * 90000, "denied", {"reason": "y" * 90000, "control": "z"})
    row = log.rows(1)[0]
    assert len(json.dumps(row)) < 1000 and row["detail"]["control"] == "z" and log.verify()["ok"]


def test_health_counts_records_without_checking_the_chain(client, monkeypatch):
    monkeypatch.setattr(api.svc.audit, "verify", None)
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["audit_records"] == api.svc.audit.count()

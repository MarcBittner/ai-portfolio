import sqlite3
import time

from cad_agent.audit import AuditLog
from cad_agent.auth import DEMO_TOKENS
from cad_agent.service import Service

AGENT = DEMO_TOKENS["demo-agent"]
VIEWER = DEMO_TOKENS["demo-viewer"]


def test_chain_verifies_and_triggers_block_edits():
    log = AuditLog(":memory:")
    for i in range(5):
        log.append("a", "x", "ok", {"i": i})
    assert log.verify()["ok"]
    assert "append-only" in log.raw_rewrite(2, "{}")
    log.db.execute("DROP TRIGGER audit_no_update")
    log.db.execute("UPDATE audit SET detail='{\"i\":99}' WHERE seq=3")
    bad = log.verify()
    assert not bad["ok"] and bad["first_bad_seq"] == 3


def test_chain_detects_deleted_record():
    log = AuditLog(":memory:")
    for i in range(4):
        log.append("a", "x", "ok", {"i": i})
    log.db.execute("DROP TRIGGER audit_no_delete")
    log.db.execute("DELETE FROM audit WHERE seq=2")
    assert not log.verify()["ok"]


def test_job_lifecycle_and_run_record():
    svc = Service(AuditLog(":memory:"))
    job = svc.submit(AGENT, "run_cad_script", {"code": "import socket\n"})
    done = svc.wait(job["id"])
    assert done["status"] == "denied"
    assert done["result"]["denied"][0]["event"] == "static-ast-check"
    rec = [r for r in svc.audit.rows(10) if r["detail"].get("job") == job["id"]]
    assert {r["action"] for r in rec} == {"submit:run_cad_script", "run:run_cad_script"}
    assert svc.audit.verify()["ok"]


def test_scope_and_schema_rejected_before_queueing():
    svc = Service(AuditLog(":memory:"))
    assert svc.submit(VIEWER, "run_cad_script", {"code": "x=1"})["status"] == "rejected"
    assert svc.submit(AGENT, "run_cad_script", {})["status"] == "rejected"
    assert svc.submit(AGENT, "nope", {})["status"] == "rejected"
    assert not svc.jobs


def test_queue_quota_per_principal():
    svc = Service(AuditLog(":memory:"))
    spin = {"code": "while True:\n    pass\n"}
    results = [svc.submit(AGENT, "run_cad_script", spin) for _ in range(8)]
    assert any(r["status"] == "rejected" and "quota" in r["error"] for r in results)
    time.sleep(0.1)


def test_audit_db_is_a_real_sqlite_file(tmp_path):
    log = AuditLog(str(tmp_path / "a.db"))
    log.append("a", "x", "ok", {})
    assert sqlite3.connect(tmp_path / "a.db").execute("select count(*) from audit").fetchone()[0] == 1

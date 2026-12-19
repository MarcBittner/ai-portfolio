import pytest

from conftest import hdr
from intake_desk import migrate, probes
from intake_desk.seed import uid


def test_every_probe_passes(client, db):
    res = probes.probes(db)
    failed = [p for p in res if not p["ok"]]
    assert len(res) >= 16
    assert not failed, [(p["title"], p["observed"]) for p in failed]


def test_probes_leave_no_trace(client, db):
    before = db.admin_rows("select (select count(*) from leads where conflict_status <> 'none') a, (select count(*) from drafts) b")[0]
    probes.probes(db)
    after = db.admin_rows("select (select count(*) from leads where conflict_status <> 'none') a, (select count(*) from drafts) b")[0]
    assert before == after


def test_user_sees_only_own_firm(client):
    for firm in ("harbor", "redwood", "mesa"):
        r = client.get("/api/leads?limit=100", headers=hdr(firm, "admin"))
        assert r.status_code == 200 and r.json()["total"] > 500
    other = client.get(f"/api/leads/{uid('lead', 'redwood', 'clean')}", headers=hdr("harbor", "admin"))
    assert other.status_code == 404
    missing = client.get("/api/leads/00000000-0000-0000-0000-000000000000", headers=hdr("harbor", "admin"))
    assert other.json() == missing.json()


def test_forged_token_has_no_identity(client, db):
    with db.as_user(None, token=f"{uid('user', 'harbor', 'admin')}.{'a' * 64}") as s:
        assert s.one("select count(*) as n from leads")["n"] == 0
        assert s.one("select app.uid() as u")["u"] is None


def test_unknown_user_is_refused(client):
    assert client.get("/api/overview").status_code == 401
    assert client.get("/api/overview", headers={"X-User": "nope"}).status_code == 401


def test_sql_box_is_read_only_and_scoped(client):
    h = hdr("harbor", "viewer")
    ok = client.post("/api/isolation/query", json={"sql": "select count(*) from leads"}, headers=h).json()
    assert int(ok["rows"][0][0]) > 500
    for bad in ("delete from leads", "select set_config('app.token','x',true)", "select 1; select 2", "select pg_sleep(5)"):
        assert client.post("/api/isolation/query", json={"sql": bad}, headers=h).status_code == 422
    leak = client.post("/api/isolation/query", json={"sql": "select * from app.secret"}, headers=h).json()
    assert "error" in leak and "42501" in leak["error"]


def test_audit_chain_verifies_then_detects_tamper(client, db):
    h = hdr("redwood", "admin")
    assert client.get("/api/audit", headers=h).json()["verified"] is True
    db.admin_exec("set session_replication_role = replica")
    with db.admin_conn() as s:
        s.exec("set session_replication_role = replica")
        s.exec("update audit_log set detail = '{\"x\": 1}' where id = (select min(id) from audit_log where firm_id = %s)", uid("firm", "redwood"))
    res = client.get("/api/audit", headers=h).json()
    assert res["verified"] is False and res["first_bad"] is not None


def test_migrations_checksum_drift(client, db):
    st = migrate.status(db)
    assert [m["applied"] for m in st[:3]] == [True, True, True]
    db.admin_exec("update schema_migrations set checksum = 'x' where version = 1")
    try:
        assert migrate.status(db)[0]["drift"] is True
        with pytest.raises(migrate.Drift):
            migrate.apply_one(db, 1)
    finally:
        db.admin_exec("update schema_migrations set checksum = %s where version = 1", st[0]["checksum"])

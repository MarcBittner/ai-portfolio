from conftest import hdr
from intake_desk import migrate, perf
from intake_desk.seed import uid


def test_rls_policy_forms_return_the_same_rows_but_different_plans(client, db):
    u = uid("user", "harbor", "admin")
    res = perf.rls_lab(db, u)
    assert res["perf_naive"]["visible_rows"] == res["perf_wrapped"]["visible_rows"] == 20000
    assert "InitPlan" in res["perf_wrapped"]["plan"] or "SubPlan" in res["perf_wrapped"]["plan"] or "Hash" in res["perf_wrapped"]["plan"]
    assert res["perf_naive"]["bench"]["p50"] > 3 * res["perf_wrapped"]["bench"]["p50"]


def test_index_migration_changes_the_plan(client, db):
    h = hdr("harbor", "admin")
    migrate.rollback_one(db, 4)
    before = client.post("/api/perf/timeline", headers=h).json()
    assert before["node"] == "Seq Scan" and not before["indexed"]
    r = client.post("/api/migrations/4/apply", headers=h).json()
    assert [s["title"] for s in r["steps"]] == ["build the index without blocking writes", "refresh planner statistics"]
    assert r["load"]["reads"]["n"] > 0 and r["load"]["writes"]["max"] < 2000
    after = client.post("/api/perf/timeline", headers=h).json()
    assert after["node"] in ("Index Scan", "Bitmap Heap Scan") and after["indexed"]
    assert after["execution_ms"] < before["execution_ms"]
    assert client.post("/api/migrations/4/apply", headers=h).json()["skipped"] is True
    migrate.rollback_one(db, 4)


def test_expand_contract_migration(client, db):
    h = hdr("harbor", "admin")
    r = client.post("/api/migrations/5/apply", headers=h).json()
    batch = next(s for s in r["steps"] if "backfill" in s["title"])
    assert batch["rows"] == 3012 and batch["batches"] >= 7
    nulls = db.admin_rows("select count(*) as n from leads where priority is null")[0]["n"]
    assert nulls == 0
    lead = client.get("/api/leads?limit=3", headers=h).json()["rows"][0]
    assert lead["priority"] in ("1", "2", "3")
    created = client.post("/api/leads", json={"name": "T Tester", "email": "t@example.com", "phone": "000", "message": "x"}, headers=hdr("harbor", "intake"))
    assert created.status_code == 200
    client.post("/api/migrations/5/rollback", headers=h)
    assert db.admin_rows("select count(*) as n from information_schema.columns where table_name = 'leads' and column_name = 'priority'")[0]["n"] == 0


def test_nplus1_counts_queries(client):
    r = client.post("/api/perf/nplus1", headers=hdr("harbor", "admin")).json()
    assert r["naive"]["queries"] == 41 and r["batched"]["queries"] == 1
    assert r["naive"]["ms"] > r["batched"]["ms"]


def test_trace_records_sql_spans(client):
    r = client.get("/api/leads?limit=5", headers=hdr("harbor", "admin"))
    t = client.get(f"/api/traces/{r.headers['X-Trace-Id']}").json()
    assert t["sql"] >= 2 and all(s["kind"] == "sql" for s in t["spans"])


def test_failure_reproduction_has_a_diagnosis(client):
    r = client.post("/api/debug/fail/cross-firm-insert")
    assert r.status_code == 403 and r.json()["diagnosis"]["table"] == "leads"
    t = client.get(f"/api/traces/{r.headers['X-Trace-Id']}").json()
    assert any(s.get("error") for s in t["spans"])


def test_eval_has_floor(client):
    r = client.get("/api/eval").json()
    assert r["n"] >= 300 and r["classification"] >= 0.8 and r["retrieval_hit3"] >= 0.8
    assert r["misses"]

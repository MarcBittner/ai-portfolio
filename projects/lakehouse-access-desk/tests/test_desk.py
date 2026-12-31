import json

from lakedesk import access
from lakedesk.server import handle


def post(path, **data):
    return handle("POST", path, json.dumps(data).encode())


def test_review_finds_each_planted_problem():
    rules = [f["rule"] for f in post("/api/access", grants=access.SAMPLE)[1]["findings"]]
    assert sorted(rules) == ["all", "everyone", "missing", "missing", "missing", "person", "role", "write"]


def test_suggested_statements_leave_nothing_to_report():
    fixed = post("/api/access/fix", grants=access.SAMPLE)[1]["grants"]
    assert post("/api/access", grants=fixed)[1]["findings"] == []
    assert "account users" not in fixed and "pat.example" not in fixed
    assert "GRANT USE SCHEMA, SELECT ON SCHEMA prod.gold_marketing TO `marketing_activation`;" in fixed


def test_double_counting_query_is_blocked_and_the_repair_passes():
    tasks = handle("GET", "/api/start")[1]["tasks"]
    bad = post("/api/sql", task="revenue", sql=tasks["revenue"]["ai"])[1]
    assert bad["verdict"] == "BLOCK" and not bad["answer_matches"]
    assert bad["total"]["got_usd"] > bad["total"]["expected_usd"]
    for name, task in tasks.items():
        assert post("/api/sql", task=name, sql=task["fixed"])[1]["verdict"] == "PASS"
        assert post("/api/sql", task=name, sql=task["ai"])[1]["verdict"] == "BLOCK"


def test_only_reading_runs_and_a_runaway_query_stops():
    for sql in ("DELETE FROM guests", "DROP TABLE bookings", "ATTACH 'x.db' AS x", "PRAGMA table_info(guests)",
                "SELECT 1; SELECT 2", "WITH RECURSIVE r(n) AS (SELECT 1 UNION ALL SELECT n+1 FROM r) SELECT n FROM r",
                "SELECT count(*) FROM payments a, payments b, payments c, payments d"):
        status, body = post("/api/sql", task="revenue", sql=sql)
        assert (status, body["field"]) == (422, "sql"), sql


def test_wrong_input_names_the_field():
    assert post("/api/access", grants="REVOKE everything")[1]["error"].startswith("line 1")
    assert post("/api/access", grants=5)[1]["field"] == "grants"
    assert handle("GET", "/api/ops?max_age=0")[1]["field"] == "max_age"
    assert handle("GET", "/api/ops?idle=x")[0] == 422


def test_rotation_limit_and_idle_limit_change_the_report():
    strict = handle("GET", "/api/ops?max_age=30&idle=10")[1]
    loose = handle("GET", "/api/ops?max_age=365&idle=80")[1]
    assert sum(bool(c["problems"]) for c in strict["credentials"]) == 5
    assert sum(bool(c["problems"]) for c in loose["credentials"]) == 1
    assert strict["saving_usd"] > loose["saving_usd"] == 0
    assert strict["pipelines"][0]["late"] == ["06:47"]

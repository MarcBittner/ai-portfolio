import pytest
from fastapi.testclient import TestClient
from helpers import tiny

from listinggate.main import app
from listinggate.planner import make_plan

client = TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def body():
    return client.get("/api/sample").json()


def test_plan_apply_and_record(body):
    ask = {**body, "product": "Unit Readiness"}
    plan = client.post("/api/plan", json=ask).json()
    done = client.post("/api/apply", json={**ask, "plan_id": plan["id"], "steps": 2})
    assert done.status_code == 200
    assert "2 of 6 steps" in done.json()["files"]["sql"]
    record = client.post("/api/record", json=ask).text
    assert "**Chosen**: Set a mask on this column only" in record and "Do not list yet" in record


def test_a_changed_file_gives_409_and_runs_nothing(body):
    ask = {**body, "product": "Unit Readiness"}
    plan = client.post("/api/plan", json=ask).json()
    ask["files"]["sql"] += "GRANT SELECT ON SCHEMA ops_prod.share TO `contractor_support`;"
    r = client.post("/api/apply", json={**ask, "plan_id": plan["id"], "steps": 1})
    assert r.status_code == 409 and r.json()["stale"] is True


def test_bad_input_is_answered_with_file_and_line(body):
    body["files"]["requests"] += "AR-999,Unit Readiness,x,PII,Approved,soon,\n"
    r = client.post("/api/review", json=body)
    assert r.status_code == 422
    assert (r.json()["file"], r.json()["line"]) == ("access_requests.csv", 13)


@pytest.mark.parametrize("change,status", [
    ({"as_of": "tomorrow"}, 422), ({"product": "Nope"}, 404), ({"files": {}}, 422)])
def test_other_wrong_requests(body, change, status):
    r = client.post("/api/plan", json={**body, "product": "Duty Roster", **change})
    assert r.status_code == status and r.json()["error"]


@pytest.mark.parametrize("sql", [
    "CREATE VIEW c.s.v AS SELECT " + "(" * 3000 + "x" + ")" * 3000 + " AS y FROM c.s.t;",
    "CREATE FUNCTION c.s.f(v STRING) RETURN " + "v || " * 4000 + "v; ALTER TABLE c.s.t ALTER COLUMN x SET MASK c.s.f;",
])
def test_deep_nesting_is_refused(body, sql):
    body["files"] = {**tiny("CREATE TABLE c.s.t (x STRING);", "", "", "P,c.s.t,x,PII,Accepted,s\n").files.model_dump()}
    body["files"]["sql"] += "GRANT USE CATALOG ON CATALOG c TO g; GRANT USE SCHEMA, SELECT ON SCHEMA c.s TO g;" + sql
    r = client.post("/api/plan", json={**body, "product": "P"})
    assert r.status_code == 422 and "nested" in r.json()["error"]


def test_view_ladders_do_not_blow_up():
    sql = "CREATE TABLE c.s.v0 (a STRING, b STRING);" + "".join(
        f"CREATE VIEW c.s.v{i} AS SELECT a || b AS a, b || a AS b FROM c.s.v{i - 1}; ALTER VIEW c.s.v{i} OWNER TO o;"
        for i in range(1, 60)) + "GRANT USE CATALOG, USE SCHEMA, SELECT ON CATALOG c TO g, o;"
    plan = make_plan(tiny(sql, "g,u\n", "", "P,c.s.v0,a,PII,Accepted,s\nP,c.s.v59,a,PII,Accepted,s\n"), "P")
    assert plan["steps"][-1]["open"] == 0


def test_a_case_too_large_for_the_machine_is_refused(body):
    groups = ", ".join(f"g{i}" for i in range(200))
    tables = "".join(f"CREATE TABLE c.s.t{i} (x STRING);" for i in range(100))
    big = tiny("CREATE TABLE c.s.t (x STRING);").files.model_copy(
        update={"sql": f"{tables}GRANT SELECT ON SCHEMA c.s TO {groups};"})
    r = client.post("/api/review", json={**body, "files": big.model_dump()})
    assert r.status_code == 422 and "too many" in r.json()["error"]


def test_a_group_name_cannot_smuggle_sql_into_the_plan(body):
    body["files"]["requests"] += "AR-999,Unit Readiness,x`; GRANT SELECT ON CATALOG ops_prod TO `y,PII,Approved,,\n"
    r = client.post("/api/plan", json={**body, "product": "Unit Readiness"})
    assert (r.status_code, r.json()["file"], r.json()["line"]) == (422, "access_requests.csv", 13)


def test_a_file_that_is_too_long_is_named_in_plain_words(body):
    body["files"]["groups"] = "x" * 200_001
    r = client.post("/api/review", json=body)
    assert r.status_code == 422
    assert r.json()["error"] == "groups.csv is too long. Each file may hold 200,000 characters."

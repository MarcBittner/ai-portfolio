from fastapi.testclient import TestClient

from specdesk import engine
from specdesk.api import app
from specdesk.data import RULES, SCHEMA

c = TestClient(app)
SRC = {"rules": RULES, "schema_sql": SCHEMA}


def run(**kw):
    r = c.post("/api/run", json={**SRC, **kw})
    assert r.status_code == 200
    return r.json()


def by_quote(result, start):
    return next(r for r in result["requirements"] if r["quote"].startswith(start))


def test_a_stale_comment_fails_replay_and_the_code_passes():
    out = run()
    stale = by_quote(out, "' Requests over 5000")
    assert not stale["passed"] and stale["contradicted"] == ["run-06", "run-07", "run-08", "run-16"]
    assert by_quote(out, "IF request.amount > 10000")["passed"]


def test_package_refuses_what_did_not_pass():
    out = run()
    good, bad = by_quote(out, "IF request.category")["id"], by_quote(out, "' Requests over 5000")["id"]
    ok = c.post("/api/package", json={**SRC, "approved": [good]})
    assert ok.status_code == 200 and ok.json()["specs"][0]["tests"]
    no = c.post("/api/package", json={**SRC, "approved": [good, bad, "R999"]})
    assert no.status_code == 409 and [x["id"] for x in no.json()["refused"]] == [bad, "R999"]


def test_resume_does_not_redo_finished_steps():
    jobs = engine.Jobs()
    first = jobs.run(RULES, SCHEMA, crash_after=2)
    assert first["status"] == "interrupted" and first["next"] == "cite"
    again = jobs.run(RULES, SCHEMA)
    assert [x["status"] for x in again["log"] if x["step"] in ("inventory", "read")] == ["reused from checkpoint"] * 2
    digest = first["log"][0]["key"].split(":")[0]
    assert [x["key"] for x in again["log"] if x["status"] == "done"] == [f"{digest}:{s}" for s in ("cite", "replay", "map")]


def test_recorded_behaviour_without_a_source_line_is_reported_not_invented():
    out = run()
    assert [(x["case"], x["what"]) for x in out["unexplained"]] == [("run-15", "finance approval"), ("run-16", "finance approval")]


def test_changed_source_changes_the_verdict_and_unreadable_lines_are_named():
    out = run(rules=RULES.replace("> 10000", "> 20000") + "PERFORM magic\n")
    assert not by_quote(out, "IF request.amount > 20000")["passed"]
    assert out["unread"] == [{"file": "rules.bas", "line": 8, "text": "PERFORM magic"}]


def test_long_input_is_refused():
    assert c.post("/api/run", json={**SRC, "rules": "x" * 4001}).status_code == 422
    assert c.post("/api/run", json={**SRC, "rules": "IF " * 1300}).status_code == 200


def test_agent_tools_outside_the_grant_are_refused():
    assert c.post("/api/tool/read_source").json()["allowed"]
    assert not c.post("/api/tool/write_source").json()["allowed"]
    assert c.post("/api/tool/read_cases").json()["result"]["requester"]["id"] == "***"
    assert c.get("/health").json() == {"ok": True}

"""One visitor's switch, queue and history never reach another visitor."""

import pytest
from fastapi.testclient import TestClient

from mktsec import runner
from mktsec.api import app


@pytest.fixture
def two():
    runner.DESKS.clear()
    a, b = TestClient(app), TestClient(app)
    a.get("/")
    b.get("/")
    return a, b


def finish(c, **body):
    rid = c.post("/api/runs", json=body).json()["id"]
    while not c.post(f"/api/runs/{rid}/step").json().get("done"):
        pass
    return rid


def test_a_kill_in_one_browser_leaves_the_other_running(two):
    a, b = two
    a.post("/api/kill?on=true")
    assert a.get("/api/kill").json()["engaged"] is True
    assert b.get("/api/kill").json()["engaged"] is False
    assert a.post("/api/runs", json={}).status_code == 409
    finish(b)
    assert b.get("/api/approvals").json()


def test_a_new_run_does_not_empty_the_other_queue_or_audit(two):
    a, b = two
    rid = finish(a)
    before = a.get("/api/approvals").json()
    finish(b)
    assert a.get("/api/approvals").json() == before
    pid = before[0]["id"]
    a.post(f"/api/approvals/{pid}/decide", json={"approve": True})
    assert b.get("/api/approvals").json()[0]["state"] == "waiting"
    assert not any(e["event"].startswith("human") for e in b.get("/api/audit").json()["events"])
    assert b.post(f"/api/runs/{rid}x/step").status_code == 404


def test_reset_gives_a_clean_desk_to_one_visitor_only(two):
    a, b = two
    finish(a)
    finish(b)
    a.post("/api/kill?on=true")
    assert a.post("/api/reset").status_code == 200
    assert a.get("/api/kill").json()["engaged"] is False
    assert a.get("/api/approvals").json() == [] and a.get("/api/fixes").json() == [] and a.get("/api/run").json() is None
    assert b.get("/api/approvals").json()


def test_desks_are_capped_and_idle_ones_dropped(monkeypatch):
    runner.DESKS.clear()
    now = [1000.0]
    monkeypatch.setattr(runner, "_now", lambda: now[0])
    first = runner.desk_for("a" * 32)
    for i in range(runner.MAX_DESKS):
        now[0] += 1
        runner.desk_for(f"{i:032x}")
    assert len(runner.DESKS) == runner.MAX_DESKS
    assert "a" * 32 not in runner.DESKS
    assert runner.desk_for("a" * 32) is not first
    now[0] += runner.IDLE_S + 1
    runner.desk_for("b" * 32)
    assert list(runner.DESKS) == ["b" * 32]


def test_a_forgotten_run_after_a_restart_is_a_plain_404_and_a_new_run_works(two):
    a, _ = two
    rid = a.post("/api/runs", json={}).json()["id"]
    runner.DESKS.clear()
    assert a.post(f"/api/runs/{rid}/step").status_code == 404
    finish(a)

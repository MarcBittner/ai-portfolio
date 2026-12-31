from fastapi.testclient import TestClient

from restoreproof.api import create_app


def rows(client):
    return {s["id"]: s for s in client.get("/api/state").json()["systems"]}


def test_first_visit():
    with TestClient(create_app()) as c:
        assert c.get("/health").status_code == 200
        state = c.get("/api/state").json()
        assert len(state["systems"]) == 5
        assert state["counts"] == {"proven": 0, "older": 0, "failed": 0, "unchecked": 5}
        assert all(s["result"] is None for s in state["systems"])
        assert "0 of 5" in state["evidence_line"]
        c.post("/api/check", json={"system": "billing"})
        line = c.post("/api/older", json={"system": "billing"}).json()["evidence_line"]
        assert "1 did not pass (1 of them restored from an older one)" in line
        c.post("/api/reset", json={})
        assert c.get("/").status_code == 200


def test_the_planted_faults_fail_and_the_others_pass():
    with TestClient(create_app()) as c:
        got = {}
        for sid in rows(c):
            r = c.post("/api/check", json={"system": sid}).json()
            got[sid] = next(s for s in r["systems"] if s["id"] == sid)["result"]
        assert {k for k, v in got.items() if not v["proven"]} == {"billing", "production"}
        assert not got["billing"]["readable"]
        production = {s["key"]: s["status"] for s in got["production"]["steps"]}
        assert production["opens"] == "passed" and production["fresh"] == "failed"
        assert production["counts"] == "failed"


def test_older_backup_recovers_and_states_the_cost():
    with TestClient(create_app()) as c:
        for sid, low, high, tried in [("billing", 33, 35, 1), ("production", 170, 185, 7)]:
            c.post("/api/check", json={"system": sid})
            r = c.post("/api/older", json={"system": sid})
            assert r.status_code == 200
            older = next(s for s in r.json()["systems"] if s["id"] == sid)["older"]
            assert low <= older["hours_lost"] <= high
            assert len(older["tried"]) == tried
            assert older["tried"][-1]["good"] and not any(t["good"] for t in older["tried"][:-1])
            assert older["records_lost"] > 0
            assert older["within_promise"] is False
        state = c.get("/api/state").json()
        assert state["counts"] == {"proven": 0, "older": 2, "failed": 0, "unchecked": 3}


def test_older_is_refused_until_a_check_has_failed():
    with TestClient(create_app()) as c:
        assert c.post("/api/older", json={"system": "billing"}).status_code == 409
        c.post("/api/check", json={"system": "signin"})
        assert c.post("/api/older", json={"system": "signin"}).status_code == 409


def test_unknown_system_and_bad_body():
    with TestClient(create_app()) as c:
        assert c.post("/api/check", json={"system": "nope"}).status_code == 404
        assert c.post("/api/check", json={"system": "x" * 500}).status_code == 422
        assert c.post("/api/check", json={}).status_code == 422


def test_visitors_are_separate_and_reset_brings_back_the_first_visit():
    application = create_app()
    with TestClient(application) as a, TestClient(application) as b:
        first = a.get("/api/state").json()
        a.post("/api/check", json={"system": "signin"})
        assert a.get("/api/state").json()["counts"]["proven"] == 1
        assert b.get("/api/state").json()["counts"]["proven"] == 0
        assert a.post("/api/reset").json() == first


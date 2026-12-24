from fastapi.testclient import TestClient

from mecmdesk.api import app

c = TestClient(app)


def rings(state):
    return [r["decision"] for r in state["rings"]]


def test_fixing_the_queue_releases_the_rings():
    h = {"x-visitor": "walk"}
    s = c.get("/api/state", headers=h).json()
    assert len(s["queue"]) == 6 and "halt" in rings(s)
    for q in s["queue"]:
        s = c.post("/api/apply", json={"fault": q["fault"]}, headers=h).json()
    assert s["failing"] == 0 and set(rings(s)) == {"healthy"}
    assert c.post("/api/reset", headers=h).json()["failing"] > 0


def test_visitors_do_not_share_fixes():
    c.post("/api/apply", json={"fault": "boundary"}, headers={"x-visitor": "a"})
    assert "boundary" in [q["fault"] for q in c.get("/api/state", headers={"x-visitor": "b"}).json()["queue"]]


def test_errors():
    h = {"x-visitor": "e"}
    assert c.get("/api/diagnose/NOPE", headers=h).status_code == 404
    assert c.post("/api/apply", json={"fault": "nope"}, headers=h).status_code == 404
    c.post("/api/apply", json={"fault": "wsus"}, headers=h)
    assert c.post("/api/apply", json={"fault": "wsus"}, headers=h).status_code == 409
    assert c.get("/health").json() == {"status": "ok"}

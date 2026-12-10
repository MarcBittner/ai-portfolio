from fastapi.testclient import TestClient

from drft import api

c = TestClient(api.app)


def test_flow():
    c.post("/api/reset", json={})
    assert c.get("/health").json()["status"] == "ok"
    s = c.get("/api/meta").json()["samples"][0]
    filed = c.post("/api/file", json={"title": s["title"], "text": s["text"]}).json()["filed"]
    assert filed
    assert c.post("/api/proposal", json={"finding": filed[0], "index": 1}).json()["allowed"] is False
    assert c.post(f"/api/findings/{filed[0]}/retest", json={"revised": ""}).status_code == 409
    r = c.post(f"/api/findings/{filed[0]}/retest", json={"revised": api.FIXED}).json()
    assert r["report"]["counts"]["verified"] == 1
    assert c.post("/api/advance", json={"days": 60}).json()["report"]["counts"]["overdue"] > 0
    assert c.get("/").status_code == 200


def test_note_checker():
    assert api.verify_note("Fix [F-001] first.", {"F-001"})[0]
    assert not api.verify_note("Fix [F-009] first.", {"F-001"})[0]
    assert not api.verify_note("Fix [F-001], 7 others wait.", {"F-001"})[0]
    assert not api.verify_note("All good.", {"F-001"})[0]

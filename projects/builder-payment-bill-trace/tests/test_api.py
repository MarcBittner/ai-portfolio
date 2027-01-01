from fastapi.testclient import TestClient

from paytrace.api import app


def client():
    return TestClient(app)


def test_health_page_and_the_whole_path():
    c = client()
    assert c.get("/health").status_code == 200
    assert "must wait" in c.get("/").text
    assert c.get("/api/state").json()["version"] == 0
    state = c.post("/api/check").json()
    assert state["result"]["payable"] == 53_730_00
    assert "BP-3107" in c.get("/api/paper/paid-bill").json()["text"]
    assert c.post("/api/paper", json={"choice": "renumbered"}).json()["version"] == 2
    assert c.post("/api/approve", json={"version": 1, "lines": ["framing"]}).status_code == 409
    lines = ["framing", "roof", "wiring", "windows"]
    assert c.post("/api/approve", json={"version": 2, "lines": lines}).status_code == 200
    assert c.post("/api/approve", json={"version": 2, "lines": lines}).status_code == 409
    assert c.post("/api/reset").json()["version"] == 0


def test_bad_input_is_refused_not_crashed():
    c = client()
    assert c.post("/api/paper", json={"choice": "x"}).status_code == 422
    assert c.post("/api/approve", json={"version": "x", "lines": []}).status_code == 422
    assert c.get("/api/paper/nothing").status_code == 404
    c.cookies.set("v", "../../etc")
    assert c.get("/api/state").status_code == 200


def test_two_browsers_are_apart():
    a, b = client(), client()
    a.post("/api/check")
    assert b.get("/api/state").json()["version"] == 0


def test_count_and_documents():
    c = client()
    count = c.get("/api/count").json()
    assert count["requests"] == 40 and count["faulted"] == 16 and count["right"] == 24
    assert c.get("/workflow").status_code == 200 and c.get("/runbook").status_code == 200

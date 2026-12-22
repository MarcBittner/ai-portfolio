from fastapi.testclient import TestClient

from alertdesk.api import app

client = TestClient(app)


def alerts():
    return {m["id"] for m in client.get("/api/board").json()["machines"] if m["alert"]}


def test_release_gate_promotes_the_better_version_and_blocks_the_others():
    assert client.get("/health").json() == {"status": "ok"}
    assert alerts() == set()
    assert client.post("/api/releases/v2/check").json()["passed"]
    assert client.post("/api/releases/v2/promote").status_code == 200
    assert len(alerts()) == 5
    for version, failing in (("v3", "Right past job in top 4"), ("v4", "Healthy machines left alone")):
        result = client.post(f"/api/releases/{version}/check").json()
        assert [r["name"] for r in result["rows"] if not r["passed"]] == [failing]
        assert client.post(f"/api/releases/{version}/promote").status_code == 409


def test_a_rejection_becomes_a_test_case_and_shows_in_monitoring():
    client.post("/api/releases/v2/promote")
    made = client.post("/api/machines/P-104/draft").json()
    before = client.post("/api/releases/v2/check").json()["cases"]
    url = f"/api/drafts/{made['id']}/review"
    assert client.post(url, json={"approve": False}).status_code == 422
    assert client.post(url, json={"approve": False, "correct_mode": "misalignment"}).status_code == 200
    assert client.post(url, json={"approve": True}).status_code == 409
    board = client.get("/api/board").json()
    assert board["corrections"] == 1 and board["monitoring"][0]["rejected"] == 1
    assert client.post("/api/releases/v2/check").json()["cases"] == before + 1


def test_unknown_names_are_404():
    assert client.post("/api/releases/v9/check").status_code == 404
    assert client.post("/api/machines/X-1/draft").status_code == 404

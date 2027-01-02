from fastapi.testclient import TestClient

from vaultcheck.app import app

client = TestClient(app)


def press(change):
    return client.post("/api/check", json={"change": change}).json()


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "Check this change" in client.get("/").text


def test_one_press_answers_with_the_count_from_the_run():
    result = press("first-draft")
    assert result["headline"] == "Do not release. 2 ways in for strangers, 0 of 5 own services cut off."
    assert result["count"]["hand"] == {"total": 60, "right": 60, "let_through": 0, "stopped": 0, "misses": []}


def test_the_browser_never_gets_a_whole_plan():
    for change in ("first-draft", "closed-properly", "live"):
        body = client.post("/api/check", json={"change": change}).text
        assert "resource_changes" not in body and "predictedResources" not in body
        assert len(body) < 60_000


def test_only_the_four_changes_can_be_asked_for():
    assert client.post("/api/check", json={"change": "../../etc/passwd"}).status_code == 422
    assert client.post("/api/check", json={}).status_code == 422

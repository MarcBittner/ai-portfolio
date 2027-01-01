from fastapi.testclient import TestClient

from ideaboard.app import app

client = TestClient(app)
FORM = {"work": "lookup", "data": "phi", "reader": "staff", "action": "suggests", "vendor": "uncovered",
        "frequency": "daily", "source": "drugs"}


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "Can this AI idea be built" in client.get("/").text
    for path in ("/app.js", "/style.css", "/api/options"):
        assert client.get(path).status_code == 200


def test_two_visitors_do_not_see_each_other():
    mine = client.post("/api/board", json={"changes": {"refill-exceptions": {"vendor": "covered"}}}).json()
    theirs = client.post("/api/board", json={}).json()
    stopped = [i["id"] for i in theirs["ideas"] if i["decision"]["stopped"]]
    assert stopped == ["refill-exceptions"] and not any(i["decision"]["stopped"] for i in mine["ideas"])


def test_bad_input_is_refused():
    for body in ({"changes": {"refill-exceptions": {"vendor": "friend"}}}, {"changes": {"nope": {}}},
                 {"added": [{"id": "new-1", "name": "x" * 61, "department": "HR", "form": FORM}]},
                 {"added": [{"id": "denial-letters", "name": "x", "department": "HR", "form": FORM}]}):
        assert client.post("/api/board", json=body).status_code == 422
    assert client.post("/api/read", json={"text": "x" * 601}).status_code == 422

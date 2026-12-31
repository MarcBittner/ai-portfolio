import pytest
from fastapi.testclient import TestClient

from mailmask.app import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def post(client, text, **more):
    return client.post("/api/check", json={"text": text, **more})


def test_health(client):
    assert client.get("/health").status_code == 200


def test_page_and_its_files(client):
    for path in ("/", "/static/app.js", "/static/style.css"):
        assert client.get(path).status_code == 200


def test_the_hold_and_the_recovery(client):
    sample = client.get("/api/samples").json()[3]
    held = post(client, sample["text"]).json()
    assert held["status"] == "held"
    assert [d["word"] for d in held["doubts"]] == ["Will"]
    assert held["reply"] is None
    assert "Held" in held["why_no_reply"]
    assert any(p["kind"] == "doubt" and p["text"] == "Will" for p in held["ai"])

    fixed = post(client, sample["text"], hide=["Will"]).json()
    assert fixed["status"] == "ready"
    assert fixed["reply"]["source"] == "recorded"
    assert "Will" in "".join(p["text"] for p in fixed["reply"]["parts"])


def test_a_typed_mail_shows_no_reply_and_says_why(client):
    got = post(client, "Hello, the app keeps freezing. Can you help?").json()
    assert got["status"] == "ready"
    assert got["reply"] is None
    assert "recorded" in got["why_no_reply"]


def test_typed_text_has_a_length_limit(client):
    assert post(client, "a" * 1000).status_code == 200
    assert post(client, "a" * 1001).status_code == 422
    assert post(client, "hi", hide=["x" * 61]).status_code == 422


def test_empty_text(client):
    got = post(client, "").json()
    assert got["status"] == "empty"
    assert got["reply"] is None


def test_one_visitor_does_not_change_what_another_sees(client):
    text = client.get("/api/samples").json()[3]["text"]
    before = post(client, text).json()
    post(client, text, hide=["Will"])
    assert post(client, text).json() == before


def test_score(client):
    assert client.get("/api/score").json()["mails"] == 60

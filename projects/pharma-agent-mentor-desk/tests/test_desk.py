import pytest
from fastapi.testclient import TestClient

from mentordesk.api import app
from mentordesk.checks import check_code, identifiers, redact


@pytest.fixture()
def client():
    with TestClient(app) as c:
        c.post("/api/reset")
        yield c


def codes(code):
    return [f["code"] for f in check_code(code)]


def test_step_limit():
    assert codes("while True:\n    go()\n") == ["no_step_limit"]
    assert codes("n = 0\nwhile True:\n    n += 1\n") == []


def test_human_gate_and_parse():
    assert codes("file_case(x)") == ["no_human_gate"]
    assert codes("if reviewer_approved(x):\n    file_case(x)") == []
    assert codes("json.loads(t)") == ["unguarded_parse"]
    assert codes("try:\n    json.loads(t)\nexcept ValueError:\n    pass") == []


def test_secret_temperature_syntax():
    assert codes("k = 'sk-abcdefgh1234'") == ["secret_in_code"]
    assert codes("f(temperature=0.9)") == ["high_temperature"]
    assert codes("f(temperature=0)") == []
    assert codes("def (") == ["syntax"]


def test_redact():
    text = "patient Jane Holloway, NHS 943 476 5919, DOB 14/03/1957"
    assert identifiers(text) == ["NHS number", "date of birth", "patient name"]
    assert identifiers(redact(text)) == []


def test_queue_order_and_kinds(client):
    queue = client.get("/api/posts").json()
    assert [p["id"] for p in queue][:2] == ["p1", "p4"]
    assert queue[0]["kind"] == "Patient data"
    assert queue[1]["kind"] == "Platform fault"
    for post in queue:
        assert client.get(f"/api/posts/{post['id']}/draft").json()["text"].startswith("Hi ")


def test_reply_needs_redaction_first(client):
    draft = client.get("/api/posts/p1/draft").json()["text"]
    assert client.post("/api/posts/p1/reply", json={"text": draft}).status_code == 409
    client.post("/api/posts/p1/redact")
    leak = client.post("/api/posts/p1/reply", json={"text": "NHS 943 476 5919"})
    assert leak.status_code == 422
    draft = client.get("/api/posts/p1/draft").json()["text"]
    assert client.post("/api/posts/p1/reply", json={"text": draft}).json()["status"] == "answered"
    assert client.post("/api/posts/p1/reply", json={"text": draft}).status_code == 409


def test_escalate_and_sessions(client):
    assert "Mentor Operations" in client.post("/api/posts/p4/escalate").json()["note"]
    body = client.get("/api/sessions").json()
    assert len(body["sessions"]) == 5
    assert body["webinar"]["learners"]
    boston = next(s for s in body["sessions"] if s["zone"] == "Boston")
    assert (boston["uk_time"], boston["local_time"]) == ("Tue 17:00", "12:00")


def test_pages(client):
    assert "mentor desk" in client.get("/").text
    assert client.get("/health").json() == {"ok": True}
    assert client.post("/api/check", json={"code": "x" * 7000}).status_code == 422
    assert client.get("/api/posts/nope/draft").status_code == 404

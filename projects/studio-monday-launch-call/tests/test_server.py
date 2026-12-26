from pathlib import Path

from fastapi.testclient import TestClient
from test_note import GOOD, HELD

from launchcall.main import MAX_BODY, create_app


def client(tmp_path: Path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<h1>page</h1>")
    (tmp_path / "404.html").write_text("<h1>There is no page at this address</h1>")
    (tmp_path / "assets" / "a.js").write_text("1")
    return TestClient(create_app(tmp_path))


def test_health_and_page(tmp_path):
    c = client(tmp_path)
    assert c.get("/health").json() == {"status": "ok"}
    page = c.get("/")
    assert page.status_code == 200
    assert "connect-src 'self'" in page.headers["content-security-policy"]
    assert page.headers["cache-control"] == "no-cache"
    assert "immutable" in c.get("/assets/a.js").headers["cache-control"]
    assert "no page" in c.get("/nowhere").text and c.get("/nowhere").status_code == 404


def test_health_answers_before_the_page_is_built(tmp_path):
    c = TestClient(create_app(tmp_path / "none"))
    assert c.get("/health").status_code == 200
    assert c.get("/").status_code == 404


def test_note_and_check(tmp_path, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    c = client(tmp_path)
    r = c.post("/api/note", json=HELD)
    assert r.status_code == 200 and "Complaints" in r.json()["text"]
    assert r.headers["cache-control"] == "private, no-store"
    r = c.post("/api/check", json={"facts": HELD, "text": GOOD + " We guarantee it."})
    assert [x["rule"] for x in r.json()["checks"] if not x["ok"]] == ["promise"]


def test_wrong_input_is_refused_in_words(tmp_path):
    c = client(tmp_path)
    for body in ({}, {**HELD, "promised": "soon"}, {**HELD, "client": "x" * 500}, {**HELD, "launch": None}):
        r = c.post("/api/note", json=body)
        assert r.status_code == 422 and isinstance(r.json()["detail"], str)
    assert c.post("/api/note", content=b"{", headers={"content-type": "application/json"}).status_code == 422
    assert c.post("/api/note", content=b"x" * (MAX_BODY + 1)).status_code == 413
    assert c.get("/api/note").status_code in (404, 405)

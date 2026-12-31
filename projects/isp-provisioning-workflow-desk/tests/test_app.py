from fastapi.testclient import TestClient

from desk.api import app

client = TestClient(app)


def test_page_and_modules_are_served():
    assert client.get("/health").json() == {"status": "ok"}
    assert "Run on 10 subscribers" in client.get("/").text
    for name in ("ui.js", "engine.js"):
        r = client.get(f"/{name}")
        assert r.status_code == 200 and "javascript" in r.headers["content-type"]

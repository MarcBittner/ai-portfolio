from fastapi.testclient import TestClient

from flowcheck.api import app


def test_health_and_page_files():
    client = TestClient(app)
    assert client.get("/health").json() == {"ok": True}
    for path in ("/", "/app.js", "/rules.js", "/sample.js", "/style.css"):
        assert client.get(path).status_code == 200, path

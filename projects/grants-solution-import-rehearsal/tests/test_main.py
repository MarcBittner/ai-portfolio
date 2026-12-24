import importlib

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path, monkeypatch):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<title>page</title>")
    (tmp_path / "assets" / "a-1.js").write_text("1")
    monkeypatch.setenv("WEB_DIST", str(tmp_path))
    from rehearsal import main
    return TestClient(importlib.reload(main).app)


def test_health_and_page(client):
    assert client.get("/health").json() == {"status": "ok"}
    page = client.get("/")
    assert "page" in page.text
    assert page.headers["cache-control"] == "no-cache"
    assert "immutable" in client.get("/assets/a-1.js").headers["cache-control"]


def test_the_page_may_not_send_a_solution_file_anywhere(client):
    assert "connect-src 'none'" in client.get("/").headers["content-security-policy"]
    assert client.post("/", content=b"PK").status_code == 405


def test_a_missing_asset_is_not_cached_for_a_year(client):
    r = client.get("/assets/gone.js")
    assert r.status_code == 404
    assert r.headers["cache-control"] == "no-cache"

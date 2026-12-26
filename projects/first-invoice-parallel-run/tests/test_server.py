import importlib

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path, monkeypatch):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<title>page</title>")
    (tmp_path / "assets" / "app-1a2b.js").write_text("1")
    monkeypatch.setenv("WEB_DIST", str(tmp_path))
    from parallelrun import main

    return TestClient(importlib.reload(main).app)


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_page_may_not_send_files_to_another_site(client):
    page = client.get("/")
    assert "connect-src 'self'" in page.headers["content-security-policy"]
    assert page.headers["cache-control"] == "no-cache"


def test_built_files_are_kept_and_missing_ones_are_not(client):
    assert "immutable" in client.get("/assets/app-1a2b.js").headers["cache-control"]
    missing = client.get("/assets/old.js")
    assert missing.status_code == 404
    assert missing.headers["cache-control"] == "no-cache"


def test_server_takes_no_uploads(client):
    assert client.post("/", content=b"account,month,total").status_code == 405

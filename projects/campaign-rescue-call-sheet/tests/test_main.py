import importlib

import pytest
from fastapi.testclient import TestClient

from callsheet import main


@pytest.fixture
def client(tmp_path, monkeypatch):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<title>Call sheet</title>")
    (tmp_path / "assets" / "a.js").write_text("1")
    monkeypatch.setenv("WEB_DIST", str(tmp_path))
    return TestClient(importlib.reload(main).app)


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_page_may_not_send_a_readers_numbers_anywhere(client):
    policy = client.get("/").headers["content-security-policy"]
    assert "connect-src 'none'" in policy and "form-action 'none'" in policy


def test_only_hashed_files_are_cached(client):
    assert client.get("/").headers["cache-control"] == "no-cache"
    assert "immutable" in client.get("/assets/a.js").headers["cache-control"]
    missing = client.get("/assets/gone.js")
    assert missing.status_code == 404 and missing.headers["cache-control"] == "no-cache"


def test_the_server_has_no_way_to_take_data(client):
    assert client.post("/", content="x").status_code == 405
    assert client.get("/../pyproject.toml").status_code == 404

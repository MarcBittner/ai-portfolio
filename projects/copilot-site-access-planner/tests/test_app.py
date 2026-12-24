import importlib

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path, monkeypatch):
    (tmp_path / "index.html").write_text("<title>planner</title>")
    monkeypatch.setenv("WEB_DIST", str(tmp_path))
    from siteplanner import main

    return TestClient(importlib.reload(main).app)


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_page_may_not_send_a_loaded_export_anywhere(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "connect-src 'none'" in r.headers["content-security-policy"]
    assert "form-action 'none'" in r.headers["content-security-policy"]


def test_there_is_no_way_to_post(client):
    assert client.post("/", content=b"x").status_code == 405


def test_unknown_path_and_escape(client):
    assert client.get("/nothing").status_code == 404
    assert client.get("/..%2f..%2fetc/passwd").status_code == 404

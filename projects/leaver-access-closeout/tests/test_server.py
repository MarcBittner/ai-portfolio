import importlib

import pytest
from fastapi.testclient import TestClient

from closeout import main


@pytest.fixture
def client(tmp_path, monkeypatch):
    (tmp_path / "index.html").write_text("<!doctype html><title>desk</title>")
    monkeypatch.setenv("WEB_DIST", str(tmp_path))
    return TestClient(importlib.reload(main).app)


def test_health(client):
    assert client.get("/health").status_code == 200


def test_page_may_not_send_data_anywhere(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "connect-src 'none'" in r.headers["content-security-policy"]
    assert "form-action 'none'" in r.headers["content-security-policy"]


def test_server_takes_no_upload(client):
    assert client.post("/", content=b"a,b\n1,2").status_code == 405

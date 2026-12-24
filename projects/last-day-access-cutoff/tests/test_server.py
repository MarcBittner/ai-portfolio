import importlib

import pytest
from fastapi.testclient import TestClient

from lastday import main


@pytest.fixture
def client(tmp_path, monkeypatch):
    (tmp_path / "index.html").write_text("<title>cut-off</title>")
    (tmp_path / "404.html").write_text("<a href='/'>Open the cut-off page</a>")
    monkeypatch.setenv("WEB_DIST", str(tmp_path))
    return TestClient(importlib.reload(main).app)


def test_health_and_page(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert "cut-off" in client.get("/").text


def test_the_browser_may_not_send_a_pasted_list_anywhere(client):
    policy = client.get("/").headers["content-security-policy"]
    assert "connect-src 'none'" in policy
    assert "form-action 'none'" in policy


def test_the_server_takes_no_data(client):
    assert client.post("/", content="way,kind").status_code == 405
    assert client.get("/../pyproject.toml").status_code == 404


def test_a_wrong_address_leads_back_to_the_page(client):
    answer = client.get("/plan")
    assert answer.status_code == 404
    assert "Open the cut-off page" in answer.text

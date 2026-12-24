import importlib

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path, monkeypatch):
    (tmp_path / "index.html").write_text("<title>rehearsal</title>")
    monkeypatch.setenv("WEB_DIST", str(tmp_path))
    from moverehearsal import main

    return TestClient(importlib.reload(main).app)


def test_health_answers_without_the_page(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_the_page_is_served_with_a_policy_that_forbids_sending_data(client):
    response = client.get("/")
    assert "rehearsal" in response.text
    assert "connect-src 'none'" in response.headers["content-security-policy"]
    assert "form-action 'none'" in response.headers["content-security-policy"]


@pytest.mark.parametrize("path", ["/", "/health", "/upload"])
def test_the_server_accepts_no_data(client, path):
    assert client.post(path, content="{}").status_code == 405


def test_an_unknown_path_is_404_and_cannot_leave_the_folder(client):
    assert client.get("/nothing-here").status_code == 404
    assert client.get("/%2e%2e/%2e%2e/etc/passwd").status_code == 404

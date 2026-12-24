import importlib

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path, monkeypatch):
    (tmp_path / "index.html").write_text("<title>gate</title>")
    monkeypatch.setenv("WEB_DIST", str(tmp_path))
    import savingsgate.main

    return TestClient(importlib.reload(savingsgate.main).app)


def test_health_and_page(client):
    assert client.get("/health").status_code == 200
    assert "gate" in client.get("/").text


def test_the_page_may_not_send_a_visitors_files_anywhere(client):
    policy = client.get("/").headers["content-security-policy"]
    assert "connect-src 'none'" in policy and "form-action 'none'" in policy
    assert client.post("/", content="kind: Node").status_code == 405


def test_nothing_outside_the_built_files_is_served(client):
    assert client.get("/../pyproject.toml").status_code == 404
    assert client.get("/%2e%2e/%2e%2e/etc/passwd").status_code == 404

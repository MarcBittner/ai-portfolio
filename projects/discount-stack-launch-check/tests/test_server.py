import pytest
from fastapi.testclient import TestClient

from launchcheck.main import create_app


@pytest.fixture
def client(tmp_path):
    (tmp_path / "index.html").write_text("the page")
    return TestClient(create_app(tmp_path))


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_page_and_worker_may_not_contact_a_server(client):
    response = client.get("/")
    assert response.text == "the page"
    policy = response.headers["content-security-policy"]
    assert "connect-src 'none'" in policy
    assert "'unsafe-eval'" not in policy


def test_unknown_address(client):
    assert client.get("/no-such-page").status_code == 404

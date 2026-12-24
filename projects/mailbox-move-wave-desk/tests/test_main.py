import pytest
from fastapi.testclient import TestClient

from wavedesk.main import create_app


@pytest.fixture
def client(tmp_path):
    (tmp_path / "index.html").write_text("<title>page</title>")
    return TestClient(create_app(tmp_path))


def test_serves_the_page_and_health(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert "page" in client.get("/").text


def test_the_page_may_only_talk_to_its_own_server(client):
    assert "connect-src 'self'" in client.get("/").headers["content-security-policy"]


def test_the_server_takes_no_uploads(client):
    assert client.post("/", content=b"Address,Type").status_code == 405


def test_health_says_when_the_page_is_missing(tmp_path):
    assert TestClient(create_app(tmp_path / "none")).get("/health").json()["status"] == "page not built"
